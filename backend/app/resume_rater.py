from collections import OrderedDict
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

from gemini_tailor import ConfigurationError, RateLimitError
from match_engine import collect_candidate_skill_evidence, match_profile_to_jd
from models import (
    AIRecruiterCritique,
    CandidateProfile,
    RateResumeResponse,
    RatingCategory,
)

logger = logging.getLogger(__name__)

METRIC_RE = re.compile(
    r"(?:\d+%|\$[\d,.]+[KMBkmb]?|\b\d+(?:\.\d+)?[xX+KMB]\b|\b\d{2,}\b)"
)

STRONG_ACTION_VERBS = {
    "accelerated", "architected", "automated", "built", "consolidated", "created",
    "cut", "decreased", "delivered", "deployed", "designed", "developed", "drove",
    "eliminated", "engineered", "established", "executed", "expanded", "implemented",
    "improved", "increased", "integrated", "launched", "led", "migrated", "modernized",
    "optimized", "orchestrated", "overhauled", "pioneered", "reduced", "refactored",
    "scaled", "secured", "shipped", "simplified", "spearheaded", "standardized",
    "streamlined", "transformed",
    # Present-tense equivalents common on active resumes
    "architect", "automate", "build", "collaborate", "deliver", "deploy", "design",
    "develop", "drive", "engineer", "enhance", "implement", "improve", "integrate",
    "lead", "maintain", "optimize", "scale", "secure", "streamline",
}

PASSIVE_PHRASES = (
    "responsible for",
    "duties included",
    "worked on",
    "helped with",
    "assisted with",
    "tasked with",
)


class GeminiCritiquePayload(BaseModel):
    verdict: str
    top_strengths: List[str] = Field(default_factory=list)
    priority_fixes: List[str] = Field(default_factory=list)


RECRUITER_CRITIQUE_SYSTEM_PROMPT = """You are a senior technical recruiter reviewing a candidate's resume.

STRICT GROUNDING RULES:
1. Base your critique ONLY on the candidate profile provided and (if present) the target job description.
2. NEVER suggest inventing or fabricating skills, metrics, employers, dates, or degrees the candidate does not possess.
3. If recommending stronger metrics, explicitly say "if measurable / where applicable" so the candidate only adds real data.
4. Keep `verdict` to 1-2 crisp sentences, `top_strengths` to 2-3 specific strengths grounded in the profile, and `priority_fixes` to 2-4 high-impact actionable edits.
"""


class RedisRatingCache:
    """Redis-backed cache for optional Gemini recruiter critiques with memory fallback."""

    def __init__(
        self,
        redis_url: Optional[str] = None,
        ttl_seconds: int = 60 * 60 * 24 * 7,
        max_memory_entries: int = 64,
        key_prefix: str = "zume:rating_ai:",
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
            raise RuntimeError("Redis disabled for this rating cache instance")
        if self._client is None:
            self._client = redis.from_url(
                self.redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                decode_responses=True,
            )
        return self._client

    def get(self, cache_key: str) -> Optional[AIRecruiterCritique]:
        namespaced = f"{self.key_prefix}{cache_key}"
        try:
            raw = self._get_client().get(namespaced)
            if raw:
                return AIRecruiterCritique.model_validate_json(raw)
        except Exception as exc:
            logger.debug(f"Rating cache Redis get skipped ({exc}); using memory")

        raw_mem = self._memory.get(namespaced)
        if raw_mem:
            self._memory.move_to_end(namespaced)
            return AIRecruiterCritique.model_validate_json(raw_mem)
        return None

    def set(self, cache_key: str, value: AIRecruiterCritique) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        serialized = value.model_dump_json()

        self._memory[namespaced] = serialized
        self._memory.move_to_end(namespaced)
        while len(self._memory) > self.max_memory_entries:
            self._memory.popitem(last=False)

        try:
            self._get_client().setex(namespaced, self.ttl_seconds, serialized)
        except Exception as exc:
            logger.debug(f"Rating cache Redis set skipped ({exc}); stored in memory")

    def delete(self, cache_key: str) -> None:
        namespaced = f"{self.key_prefix}{cache_key}"
        self._memory.pop(namespaced, None)
        try:
            self._get_client().delete(namespaced)
        except Exception:
            pass


def _score_to_grade(score: float) -> str:
    if score >= 93:
        return "A+"
    if score >= 88:
        return "A"
    if score >= 83:
        return "A-"
    if score >= 78:
        return "B+"
    if score >= 72:
        return "B"
    if score >= 65:
        return "B-"
    if score >= 58:
        return "C+"
    if score >= 50:
        return "C"
    return "D"


def _status_for_ratio(score: float, max_score: float) -> str:
    if max_score <= 0:
        return "warn"
    ratio = score / max_score
    if ratio >= 0.78:
        return "strong"
    if ratio >= 0.48:
        return "fair"
    return "weak"


def rate_resume_local(
    profile: CandidateProfile,
    job_description: str = "",
) -> RateResumeResponse:
    """Rate a CandidateProfile deterministically with zero AI calls."""
    strengths: List[str] = []
    improvements: List[str] = []

    all_bullets = [b.strip() for e in profile.experience for b in e.bullets if b.strip()] + [
        b.strip() for p in profile.projects for b in p.bullets if b.strip()
    ]

    # 1. Impact & Quantification (25 pts)
    if not all_bullets:
        impact_score = 0.0
        impact_detail = "No accomplishment bullets found in experience or projects."
        improvements.append(
            "Add bullet points under your roles and projects highlighting real work and measurable outcomes."
        )
    else:
        quantified = sum(1 for b in all_bullets if METRIC_RE.search(b))
        action_start = sum(
            1
            for b in all_bullets
            if b.split()[0].strip(".,:;").lower() in STRONG_ACTION_VERBS
        )
        passive_count = sum(
            1 for b in all_bullets if any(p in b.lower() for p in PASSIVE_PHRASES)
        )
        quant_ratio = min(1.0, quantified / max(2, len(all_bullets) * 0.35))
        verb_ratio = action_start / len(all_bullets)
        passive_penalty = min(5.0, passive_count * 2.0)
        impact_score = max(
            0.0, min(25.0, round(quant_ratio * 15.0 + verb_ratio * 10.0 - passive_penalty, 1))
        )
        impact_detail = (
            f"{quantified} of {len(all_bullets)} bullet(s) contain metrics; "
            f"{action_start} start with strong action verbs."
        )
        if quantified >= 2:
            strengths.append(f"Strong quantified impact across {quantified} bullet(s).")
        else:
            improvements.append(
                "Quantify real outcomes (latency, %, scale, users, or time saved) where measurable."
            )
        if passive_count > 0:
            improvements.append(
                f"Replace passive phrasing ('responsible for' / 'worked on') in {passive_count} bullet(s) with direct action verbs."
            )

    # 2. Clarity & Conciseness (20 pts)
    summary_words = len(profile.summary.split()) if profile.summary.strip() else 0
    if not all_bullets and summary_words == 0:
        clarity_score = 0.0
        clarity_detail = "Summary and bullet points are empty."
    else:
        long_bullets = sum(1 for b in all_bullets if len(b.split()) > 36)
        short_bullets = sum(1 for b in all_bullets if len(b.split()) < 5)
        unique_bullets = len({b.lower() for b in all_bullets})
        duplicate_count = len(all_bullets) - unique_bullets

        clarity_raw = 20.0
        if summary_words == 0:
            clarity_raw -= 5.0
            improvements.append("Add a concise 2–3 sentence summary tailored to your target role.")
        elif summary_words > 85:
            clarity_raw -= 3.0
            improvements.append(f"Trim your summary ({summary_words} words) toward 35–70 words for quick scanning.")
        elif summary_words >= 20:
            strengths.append("Concise, well-scoped professional summary.")

        clarity_raw -= min(6.0, long_bullets * 2.0)
        clarity_raw -= min(4.0, short_bullets * 1.5)
        clarity_raw -= min(4.0, duplicate_count * 2.0)
        clarity_score = max(0.0, min(20.0, round(clarity_raw, 1)))

        if long_bullets > 0:
            improvements.append(
                f"Split or tighten {long_bullets} overly long bullet(s) (>36 words) for 6-second recruiter scans."
            )
        clarity_detail = (
            f"Summary {summary_words} words; {long_bullets} dense bullet(s), {short_bullets} ultra-short stub(s)."
        )

    # 3. Structure & ATS Completeness (20 pts)
    p = profile.personal
    struct_score = 0.0
    if p.name.strip():
        struct_score += 3.0
    if p.email.strip():
        struct_score += 3.0
    if p.phone.strip() or p.location.strip():
        struct_score += 2.0
    if p.linkedin.strip() or p.github.strip() or p.website.strip():
        struct_score += 2.0
    if profile.experience:
        dated_exp = sum(1 for e in profile.experience if e.duration.strip())
        struct_score += 5.0 * (dated_exp / len(profile.experience))
    if profile.education:
        struct_score += 2.5
    if profile.skills:
        struct_score += 2.5
    struct_score = round(min(20.0, struct_score), 1)
    struct_detail = (
        f"Contact {'complete' if (p.name and p.email) else 'incomplete'}; "
        f"{len(profile.experience)} role(s), {len(profile.education)} education, {len(profile.projects)} project(s)."
    )
    if struct_score >= 17:
        strengths.append("Clean ATS-ready structure with complete contact links and dated history.")
    elif not (p.name.strip() and p.email.strip()):
        improvements.append("Ensure full name and email address are populated in Personal Info.")

    # 4. Skill Evidence Strength (10 pts)
    if not profile.skills:
        evidence_score = 0.0
        evidence_detail = "No skills listed."
        improvements.append("Add your verified core skills so ATS keyword matching can verify them.")
    else:
        ev_map = collect_candidate_skill_evidence(profile)
        backed = 0
        for s in profile.skills:
            s_low = s.strip().lower()
            locs = None
            for k, v in ev_map.items():
                if k.lower() == s_low or s_low in k.lower():
                    locs = v
                    break
            if locs and any(loc != "Skills" for loc in locs):
                backed += 1
        backed_ratio = backed / len(profile.skills)
        evidence_score = round(min(10.0, 4.0 + backed_ratio * 6.0), 1)
        evidence_detail = f"{backed} of {len(profile.skills)} listed skill(s) are directly evidenced in roles, projects, or certs."
        if backed_ratio >= 0.5:
            strengths.append(f"{backed} skills are backed by concrete experience or project evidence.")
        else:
            improvements.append(
                "Reference your key listed skills inside actual role or project bullets where you used them."
            )

    categories: List[RatingCategory] = [
        RatingCategory(
            id="impact",
            label="Impact & Quantification",
            score=impact_score,
            max_score=25.0,
            status=_status_for_ratio(impact_score, 25.0),
            detail=impact_detail,
        ),
        RatingCategory(
            id="clarity",
            label="Clarity & Conciseness",
            score=clarity_score,
            max_score=20.0,
            status=_status_for_ratio(clarity_score, 20.0),
            detail=clarity_detail,
        ),
        RatingCategory(
            id="structure",
            label="Structure & ATS Readiness",
            score=struct_score,
            max_score=20.0,
            status=_status_for_ratio(struct_score, 20.0),
            detail=struct_detail,
        ),
        RatingCategory(
            id="evidence",
            label="Skill Evidence Strength",
            score=evidence_score,
            max_score=10.0,
            status=_status_for_ratio(evidence_score, 10.0),
            detail=evidence_detail,
        ),
    ]

    # 5. Role Alignment (25 pts when JD is provided)
    jd_trimmed = (job_description or "").strip()
    if jd_trimmed:
        match_report = match_profile_to_jd(profile, jd_trimmed)
        align_score = round((match_report.overall_score / 100.0) * 25.0, 1)
        categories.append(
            RatingCategory(
                id="alignment",
                label="Target Role Alignment",
                score=align_score,
                max_score=25.0,
                status=_status_for_ratio(align_score, 25.0),
                detail=match_report.summary,
            )
        )
        overall_score = round(
            min(100.0, impact_score + clarity_score + struct_score + evidence_score + align_score),
            1,
        )
        if match_report.missing_required_skills:
            improvements.append(
                f"Honest JD gaps not in your profile: {', '.join(match_report.missing_required_skills[:5])}."
            )
    else:
        base_sum = impact_score + clarity_score + struct_score + evidence_score
        overall_score = round(min(100.0, (base_sum / 75.0) * 100.0), 1)
        improvements.append("Paste a target job description in Step 02 to include Role Alignment in your score.")

    grade = _score_to_grade(overall_score)
    summary = (
        f"Resume scored {overall_score}/100 ({grade}) across "
        f"{'5 rubric dimensions including target role alignment' if jd_trimmed else '4 core resume quality dimensions'}."
    )

    return RateResumeResponse(
        overall_score=overall_score,
        grade=grade,
        summary=summary,
        categories=categories,
        strengths=strengths[:5],
        improvements=improvements[:6],
        ai_critique=None,
    )


class GeminiResumeRater:
    """Combines local deterministic resume rating with optional cached Gemini recruiter critique."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        generator: Optional[Callable[[str, str], GeminiCritiquePayload]] = None,
        cache: Optional[RedisRatingCache] = None,
    ) -> None:
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self._generator = generator
        self._cache = cache or RedisRatingCache()

    def _compute_cache_key(self, profile: CandidateProfile, job_description: str) -> str:
        payload = {
            "profile": profile.model_dump(mode="json"),
            "job_description": re.sub(r"\s+", " ", (job_description or "").strip()),
            "model": self.model_name,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    def _default_generate(self, prompt: str, model_name: str) -> GeminiCritiquePayload:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ConfigurationError("GEMINI_API_KEY is not configured in backend/.env.")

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
                        response_schema=GeminiCritiquePayload,
                        system_instruction=RECRUITER_CRITIQUE_SYSTEM_PROMPT,
                    ),
                )
                if getattr(response, "parsed", None) is not None:
                    parsed = response.parsed
                    if isinstance(parsed, GeminiCritiquePayload):
                        return parsed
                    return GeminiCritiquePayload.model_validate(parsed)
                return GeminiCritiquePayload.model_validate_json(response.text or "")
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                is_transient = "429" in msg or "503" in msg or "resource_exhausted" in msg or "quota" in msg
                if is_transient and attempt == 0:
                    time.sleep(1.5)
                    continue
                if "429" in msg or "resource_exhausted" in msg or "quota" in msg:
                    raise RateLimitError(
                        "Gemini free-tier rate limit reached. Please wait a moment and try again."
                    ) from exc
                raise
        raise RuntimeError(f"Gemini critique failed: {last_exc}")

    def rate(
        self,
        profile: CandidateProfile,
        job_description: str = "",
        include_ai_critique: bool = False,
        force_refresh: bool = False,
    ) -> RateResumeResponse:
        report = rate_resume_local(profile, job_description)
        if not include_ai_critique:
            return report

        cache_key = self._compute_cache_key(profile, job_description)
        if not force_refresh:
            cached = self._cache.get(cache_key)
            if cached is not None:
                cached_copy = cached.model_copy(deep=True)
                cached_copy.cached = True
                report.ai_critique = cached_copy
                return report

        prompt_data = {
            "candidate_profile": profile.model_dump(mode="json"),
            "local_score_summary": report.summary,
            "target_job_description": (job_description or "").strip(),
        }
        prompt = (
            "Provide a grounded recruiter critique of this resume without suggesting "
            "any fabricated facts or unverified skills.\n\n"
            + json.dumps(prompt_data, indent=2)
        )
        gen_fn = self._generator or self._default_generate
        payload = gen_fn(prompt, self.model_name)

        critique = AIRecruiterCritique(
            verdict=payload.verdict,
            top_strengths=payload.top_strengths,
            priority_fixes=payload.priority_fixes,
            model_used=self.model_name,
            cached=False,
        )
        self._cache.set(cache_key, critique.model_copy(deep=True))
        report.ai_critique = critique
        return report
