from collections import OrderedDict
import copy
import hashlib
import json
import logging
import os
import re
import time
from typing import Callable, List, Optional, Tuple

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
import redis

from models import (
    CandidateProfile,
    ParseVerificationMeta,
    VerifyParseResponse,
)

logger = logging.getLogger(__name__)


class GeminiParseAuditPayload(BaseModel):
    """Structured audit + correction output returned by Gemini."""

    is_accurate: bool = True
    issues_found: List[str] = Field(default_factory=list)
    corrected_profile: CandidateProfile


PARSE_AUDIT_SYSTEM_PROMPT = """You are a strict resume extraction auditor. You receive:
1. `raw_text`: verbatim text extracted from a candidate's PDF/DOCX/TXT resume.
2. `local_profile`: structured JSON produced by a deterministic local parser.

YOUR TASK:
1. Compare `local_profile` carefully against `raw_text`.
2. Set `is_accurate = true` ONLY if all sections (personal contact info, headline, summary, experience entries with company/position/location/duration/bullets, projects with name/role/url/technologies/bullets, education, skills, certifications, languages, custom sections) are accurate, complete, and cleanly separated.
3. If ANY defect exists (e.g., wrapped bullets split into separate jobs/projects, missing skills or entries, swapped company/location, missing project URL, unicode bullet characters left in text, missing headline/website/phone), set `is_accurate = false`, list each concrete defect concisely in `issues_found`, and return the fixed `corrected_profile`.
4. If `is_accurate = true`, return `local_profile` unchanged in `corrected_profile` with `issues_found = []`.

NON-NEGOTIABLE GROUNDING RULES:
- NEVER invent, guess, or infer ANY information (email, phone, URL, date, company, degree, GPA, skill, or bullet) that is NOT explicitly present in `raw_text`.
- Missing fields MUST remain empty string "" or empty list [].
- Preserve wording faithfully from `raw_text` (only join wrapped line breaks cleanly and strip leading bullet symbols).
"""


class RedisParseCache:
    """Redis-backed cache for Gemini parse verification results with in-memory fallback."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        ttl_seconds: int = 60 * 60 * 24 * 7,
        max_memory_entries: int = 64,
        key_prefix: str = "zume:parse_verify:",
        enabled: bool = True,
    ) -> None:
        self.redis_url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.ttl_seconds = ttl_seconds
        self.max_memory_entries = max_memory_entries
        self.key_prefix = key_prefix
        self.enabled = enabled
        self._memory: OrderedDict[str, str] = OrderedDict()
        self._client = None

    def _get_client(self):
        if not self.enabled:
            raise RuntimeError("Redis disabled for this parse cache instance")
        if self._client is None:
            self._client = redis.from_url(
                self.redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                decode_responses=True,
            )
        return self._client

    def get(self, cache_key: str) -> Optional[VerifyParseResponse]:
        namespaced = f"{self.key_prefix}{cache_key}"
        try:
            raw = self._get_client().get(namespaced)
            if raw:
                return VerifyParseResponse.model_validate_json(raw)
        except Exception as exc:
            logger.debug(f"Parse cache Redis get skipped ({exc}); checking memory")

        raw_mem = self._memory.get(namespaced)
        if raw_mem:
            self._memory.move_to_end(namespaced)
            return VerifyParseResponse.model_validate_json(raw_mem)
        return None

    def set(self, cache_key: str, value: VerifyParseResponse) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        serialized = value.model_dump_json()

        self._memory[namespaced] = serialized
        self._memory.move_to_end(namespaced)
        while len(self._memory) > self.max_memory_entries:
            self._memory.popitem(last=False)

        try:
            self._get_client().setex(namespaced, self.ttl_seconds, serialized)
        except Exception as exc:
            logger.debug(f"Parse cache Redis set skipped ({exc}); stored in memory")

    def delete(self, cache_key: str) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        self._memory.pop(namespaced, None)
        try:
            self._get_client().delete(namespaced)
        except Exception:
            pass


def _strip_url_scheme(val: str) -> str:
    return re.sub(r"^https?://(?:www\.)?", "", val.strip(), flags=re.IGNORECASE).rstrip("/")


def _sanitize_corrected_profile(
    raw_text: str,
    local_profile: CandidateProfile,
    corrected: CandidateProfile,
) -> Tuple[CandidateProfile, List[str]]:
    """Ensure deterministic IDs and verify contact fields exist in raw_text."""
    out = copy.deepcopy(corrected)
    guard_notes: List[str] = []
    raw_lower = raw_text.lower()

    # Deterministic entry IDs
    for idx, exp in enumerate(out.experience, start=1):
        if not exp.id:
            exp.id = f"exp-{idx}"
    for idx, edu in enumerate(out.education, start=1):
        if not edu.id:
            edu.id = f"edu-{idx}"
    for idx, proj in enumerate(out.projects, start=1):
        if not proj.id:
            proj.id = f"proj-{idx}"
    for idx, cs in enumerate(out.custom_sections, start=1):
        if not cs.id:
            cs.id = f"custom-{idx}"

    # Verify contact URLs/email against raw_text so hallucinated contacts cannot slip in
    for field_name in ("email", "linkedin", "github", "website"):
        new_val = getattr(out.personal, field_name, "").strip()
        old_val = getattr(local_profile.personal, field_name, "").strip()
        if new_val and new_val != old_val:
            needle = _strip_url_scheme(new_val).lower()
            if needle and needle not in raw_lower:
                setattr(out.personal, field_name, old_val)
                guard_notes.append(
                    f"Reverted ungrounded {field_name} '{new_val}' not found in raw text."
                )

    return out, guard_notes


class GeminiParseVerifier:
    """Audits local parser output against raw_text with Gemini and auto-corrects defects."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        generator: Optional[Callable[[str, str], GeminiParseAuditPayload]] = None,
        cache: Optional[RedisParseCache] = None,
    ) -> None:
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self._generator = generator
        self._cache = cache or RedisParseCache()

    def _compute_cache_key(
        self, raw_text: str, local_profile: CandidateProfile
    ) -> str:
        payload = {
            "raw_text": re.sub(r"\s+", " ", raw_text.strip()),
            "local_profile": local_profile.model_dump(mode="json"),
            "model": self.model_name,
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode("utf-8")
        ).hexdigest()

    def _default_generate(
        self, prompt: str, model_name: str
    ) -> GeminiParseAuditPayload:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=30000),
        )
        last_exc: Optional[Exception] = None
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        response_mime_type="application/json",
                        response_schema=GeminiParseAuditPayload,
                        system_instruction=PARSE_AUDIT_SYSTEM_PROMPT,
                    ),
                )
                if getattr(response, "parsed", None) is not None:
                    parsed = response.parsed
                    if isinstance(parsed, GeminiParseAuditPayload):
                        return parsed
                    return GeminiParseAuditPayload.model_validate(parsed)
                return GeminiParseAuditPayload.model_validate_json(response.text or "")
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                if attempt == 0 and any(
                    tok in msg for tok in ("429", "503", "resource_exhausted", "quota")
                ):
                    time.sleep(1.5)
                    continue
                raise
        raise RuntimeError(f"Gemini parse audit failed: {last_exc}")

    def verify_and_correct(
        self,
        raw_text: str,
        local_profile: CandidateProfile,
        force_refresh: bool = False,
    ) -> VerifyParseResponse:
        if not raw_text or not raw_text.strip():
            return VerifyParseResponse(
                profile=local_profile,
                verification=ParseVerificationMeta(
                    status="skipped",
                    is_accurate=True,
                    issues_found=["No extracted text available to verify."],
                    model_used=self.model_name,
                    cached=False,
                ),
            )

        if not self._generator and not os.getenv("GEMINI_API_KEY", "").strip():
            return VerifyParseResponse(
                profile=local_profile,
                verification=ParseVerificationMeta(
                    status="skipped",
                    is_accurate=True,
                    issues_found=["GEMINI_API_KEY not configured; using local parse."],
                    model_used=self.model_name,
                    cached=False,
                ),
            )

        cache_key = self._compute_cache_key(raw_text, local_profile)
        if not force_refresh:
            cached_resp = self._cache.get(cache_key)
            if cached_resp is not None:
                cached_copy = cached_resp.model_copy(deep=True)
                cached_copy.verification.cached = True
                return cached_copy

        prompt = (
            "Audit `local_profile` against `raw_text` and return `GeminiParseAuditPayload`.\n\n"
            + json.dumps(
                {
                    "raw_text": raw_text,
                    "local_profile": local_profile.model_dump(mode="json"),
                },
                indent=2,
            )
        )

        gen_fn = self._generator or self._default_generate
        try:
            audit = gen_fn(prompt, self.model_name)
        except Exception as exc:
            logger.warning(f"Gemini parse verification failed; falling back to local parse: {exc}")
            return VerifyParseResponse(
                profile=local_profile,
                verification=ParseVerificationMeta(
                    status="error",
                    is_accurate=True,
                    issues_found=[
                        f"Gemini verification unavailable ({type(exc).__name__}); using local parse."
                    ],
                    model_used=self.model_name,
                    cached=False,
                ),
            )

        if audit.is_accurate:
            final_profile = copy.deepcopy(local_profile)
            status = "verified"
            issues = list(audit.issues_found)
        else:
            final_profile, guard_notes = _sanitize_corrected_profile(
                raw_text, local_profile, audit.corrected_profile
            )
            status = "corrected"
            issues = list(audit.issues_found) + guard_notes

        result = VerifyParseResponse(
            profile=final_profile,
            verification=ParseVerificationMeta(
                status=status,
                is_accurate=audit.is_accurate,
                issues_found=issues,
                model_used=self.model_name,
                cached=False,
            ),
        )
        self._cache.set(cache_key, result.model_copy(deep=True))
        return result
