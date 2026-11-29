from collections import OrderedDict
import copy
import hashlib
import json
import logging
import os
import re
import time
from typing import Callable, Dict, List, Optional, Set

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from jd_analyzer import canonicalize_skill, extract_canonical_skills
from match_engine import collect_candidate_skill_evidence, match_profile_to_jd
from models import (
    CandidateProfile,
    MatchGapReport,
    TailorChange,
    TailorResumeRequest,
    TailorResumeResponse,
    VerificationReport,
)

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when GEMINI_API_KEY is missing or misconfigured."""


class RateLimitError(Exception):
    """Raised when Gemini free-tier quota or rate limits reject the request."""


class TailoredExperienceBullets(BaseModel):
    id: str
    bullets: List[str] = Field(default_factory=list)


class TailoredProjectBullets(BaseModel):
    id: str
    bullets: List[str] = Field(default_factory=list)


class GeminiTailorPayload(BaseModel):
    """Structured response schema for Gemini.

    Intentionally excludes personal details, companies, titles, dates, education,
    and certifications so immutable facts cannot be altered by the LLM.
    """

    summary: str = ""
    experience: List[TailoredExperienceBullets] = Field(default_factory=list)
    projects: List[TailoredProjectBullets] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    changes: List[TailorChange] = Field(default_factory=list)


STRICT_GROUNDING_SYSTEM_PROMPT = """You are a precise resume editor helping a candidate tailor their existing resume to a target job description.

NON-NEGOTIABLE GROUNDING RULES:
1. NEVER invent, infer, or add any skill, tool, programming language, framework, certification, metric/number, company, title, date, or accomplishment that is NOT explicitly present in the candidate's verified profile.
2. If the job description asks for skills the candidate does NOT have (listed under missing_skills), DO NOT add them anywhere in the summary, bullets, or skills list. Leave gaps unaddressed rather than fabricating qualifications.
3. You may ONLY:
   - Rewrite the professional summary using ONLY facts, roles, years, and skills already in the candidate profile so it highlights relevance to the target role.
   - Reorder and sharpen the wording of existing experience/project bullets (using active verbs and matching terminology ONLY when it accurately describes the candidate's actual work). Keep the exact entry ids.
   - Reorder the candidate's existing skills so the most job-relevant verified skills appear first. Every skill returned must come from the candidate's verified profile.
4. Keep every numeric metric strictly grounded in the candidate's original bullets. Do not invent percentages, dollar amounts, or team sizes.
5. Document each meaningful edit in `changes` with `section`, `entry_id`, `reason`, `before`, and `after`.
"""

NUMERIC_TOKEN_RE = re.compile(r"(?:\$?\d+(?:[.,]\d+)?%?[xX+KMBkmb]?)")


def _extract_numeric_tokens(text: str) -> Set[str]:
    return {tok.lower() for tok in NUMERIC_TOKEN_RE.findall(text or "") if any(c.isdigit() for c in tok)}


def _profile_raw_corpus(profile: CandidateProfile) -> str:
    parts: List[str] = [
        profile.personal.name,
        profile.personal.headline,
        profile.summary,
        *profile.skills,
        *profile.languages,
    ]
    for exp in profile.experience:
        parts.extend([exp.position, exp.company, exp.location, exp.duration, *exp.bullets])
    for edu in profile.education:
        parts.extend([edu.institution, edu.degree, edu.field, edu.duration, edu.gpa, *edu.highlights])
    for proj in profile.projects:
        parts.extend([proj.name, proj.role, proj.duration, *proj.technologies, *proj.bullets])
    for cert in profile.certifications:
        parts.extend([cert.name, cert.issuer, cert.date])
    for cs in profile.custom_sections:
        parts.extend([cs.title, *cs.items, cs.raw_text])
    return "\n".join(p for p in parts if p)


def assemble_and_verify(
    original: CandidateProfile,
    payload: GeminiTailorPayload,
    before_match: MatchGapReport,
) -> tuple[CandidateProfile, VerificationReport]:
    """Assemble tailored profile with locked immutable fields and local anti-hallucination checks."""
    tailored = copy.deepcopy(original)
    blocked_additions: List[str] = []
    warnings: List[str] = []

    # 1. Summary
    if payload.summary and payload.summary.strip():
        tailored.summary = payload.summary.strip()

    # 2. Experience bullets matched strictly by existing id (company/position/duration locked)
    exp_updates = {item.id: item.bullets for item in payload.experience if item.id}
    for exp in tailored.experience:
        if exp.id in exp_updates:
            cleaned = [b.strip() for b in exp_updates[exp.id] if b and b.strip()]
            if cleaned:
                exp.bullets = cleaned

    # 3. Project bullets matched strictly by existing id
    proj_updates = {item.id: item.bullets for item in payload.projects if item.id}
    for proj in tailored.projects:
        if proj.id in proj_updates:
            cleaned = [b.strip() for b in proj_updates[proj.id] if b and b.strip()]
            if cleaned:
                proj.bullets = cleaned

    # 4. Enforce skills strictly against verified original skills & evidence
    evidence = collect_candidate_skill_evidence(original)
    allowed_lower: Set[str] = {s.strip().lower() for s in original.skills if s.strip()}
    allowed_canon: Set[str] = {canonicalize_skill(s).lower() for s in original.skills if s.strip()}
    allowed_canon.update(k.lower() for k in evidence.keys())

    verified_skills: List[str] = []
    seen_skills: Set[str] = set()
    for skill in payload.skills:
        s_clean = skill.strip()
        if not s_clean:
            continue
        s_low = s_clean.lower()
        c_low = canonicalize_skill(s_clean).lower()
        if s_low in allowed_lower or c_low in allowed_canon:
            if s_low not in seen_skills:
                seen_skills.add(s_low)
                verified_skills.append(s_clean)
        else:
            if s_clean not in blocked_additions:
                blocked_additions.append(s_clean)

    # Preserve any verified original skills not explicitly dropped or fall back if empty
    if verified_skills:
        for orig_s in original.skills:
            if orig_s.strip().lower() not in seen_skills:
                seen_skills.add(orig_s.strip().lower())
                verified_skills.append(orig_s)
        tailored.skills = verified_skills
    else:
        tailored.skills = list(original.skills)

    # 5. Check whether any missing JD skill leaked into tailored prose
    missing_jd_skills = set(
        before_match.missing_required_skills + before_match.missing_preferred_skills
    )
    tailored_prose = "\n".join(
        [
            tailored.summary,
            *[b for e in tailored.experience for b in e.bullets],
            *[b for p in tailored.projects for b in p.bullets],
        ]
    )
    prose_skills = set(extract_canonical_skills(tailored_prose))
    leaked_skills = sorted(missing_jd_skills & prose_skills)
    for leaked in leaked_skills:
        warnings.append(
            f"Missing JD skill '{leaked}' appeared in tailored text despite not being in your original profile."
        )

    # 6. Check for ungrounded new numeric tokens / metrics
    orig_numbers = _extract_numeric_tokens(_profile_raw_corpus(original))
    tailored_numbers = _extract_numeric_tokens(tailored_prose)
    new_numbers = sorted(tailored_numbers - orig_numbers)
    if new_numbers:
        warnings.append(
            f"New numeric value(s) not found in original profile: {', '.join(new_numbers)}"
        )

    passed = (len(blocked_additions) == 0) and (len(warnings) == 0)
    return tailored, VerificationReport(
        passed=passed,
        blocked_additions=blocked_additions,
        warnings=warnings,
    )


class GeminiTailorService:
    """Single-call Gemini tailoring service with input-hash cache and local verification."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        max_cache_size: int = 64,
        generator: Optional[Callable[[str, str], GeminiTailorPayload]] = None,
    ) -> None:
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.max_cache_size = max_cache_size
        self._generator = generator
        self._cache: OrderedDict[str, TailorResumeResponse] = OrderedDict()

    def _compute_cache_key(self, request: TailorResumeRequest) -> str:
        payload = {
            "profile": request.profile.model_dump(mode="json"),
            "job_description": re.sub(r"\s+", " ", request.job_description.strip()),
            "focus_notes": request.focus_notes.strip(),
            "model": self.model_name,
        }
        encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _default_generate(self, prompt: str, model_name: str) -> GeminiTailorPayload:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ConfigurationError(
                "GEMINI_API_KEY is not configured in backend/.env."
            )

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
                        temperature=0.2,
                        response_mime_type="application/json",
                        response_schema=GeminiTailorPayload,
                        system_instruction=STRICT_GROUNDING_SYSTEM_PROMPT,
                    ),
                )
                if getattr(response, "parsed", None) is not None:
                    parsed = response.parsed
                    if isinstance(parsed, GeminiTailorPayload):
                        return parsed
                    return GeminiTailorPayload.model_validate(parsed)

                raw_text = response.text or ""
                return GeminiTailorPayload.model_validate_json(raw_text)
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                is_transient = "429" in msg or "resource_exhausted" in msg or "503" in msg or "quota" in msg
                if is_transient and attempt == 0:
                    time.sleep(1.5)
                    continue
                if "429" in msg or "resource_exhausted" in msg or "quota" in msg:
                    raise RateLimitError(
                        "Gemini free-tier rate limit reached. Please wait a moment and try again."
                    ) from exc
                raise

        raise RuntimeError(f"Gemini generation failed: {last_exc}")

    def _build_prompt(
        self,
        profile: CandidateProfile,
        job_description: str,
        before_match: MatchGapReport,
        focus_notes: str,
    ) -> str:
        prompt_data = {
            "verified_candidate_profile": profile.model_dump(mode="json"),
            "target_job_analysis": before_match.jd_analysis.model_dump(mode="json"),
            "matched_skills": [m.skill for m in before_match.matched_required_skills],
            "missing_skills_do_not_fabricate": (
                before_match.missing_required_skills
                + before_match.missing_preferred_skills
            ),
            "focus_notes": focus_notes.strip(),
            "target_job_description": job_description.strip(),
        }
        return (
            "Tailor ONLY the summary, existing experience/project bullet phrasing/order, "
            "and existing skills priority for the candidate profile below to align with the "
            "target job description. Do NOT add any missing skill or invent metrics.\n\n"
            + json.dumps(prompt_data, indent=2)
        )

    def tailor(self, request: TailorResumeRequest) -> TailorResumeResponse:
        if not request.job_description or not request.job_description.strip():
            raise ValueError("Job description cannot be empty.")

        cache_key = self._compute_cache_key(request)
        if not request.force_refresh and cache_key in self._cache:
            self._cache.move_to_end(cache_key)
            cached_resp = self._cache[cache_key].model_copy(deep=True)
            cached_resp.cached = True
            return cached_resp

        before_match = match_profile_to_jd(request.profile, request.job_description)
        prompt = self._build_prompt(
            request.profile,
            request.job_description,
            before_match,
            request.focus_notes,
        )

        generate_fn = self._generator or self._default_generate
        payload = generate_fn(prompt, self.model_name)

        tailored_profile, verification = assemble_and_verify(
            request.profile, payload, before_match
        )
        after_match = match_profile_to_jd(tailored_profile, request.job_description)

        response = TailorResumeResponse(
            tailored_profile=tailored_profile,
            changes=payload.changes,
            before_match=before_match,
            after_match=after_match,
            verification=verification,
            model_used=self.model_name,
            cached=False,
        )

        self._cache[cache_key] = response.model_copy(deep=True)
        self._cache.move_to_end(cache_key)
        while len(self._cache) > self.max_cache_size:
            self._cache.popitem(last=False)

        return response
