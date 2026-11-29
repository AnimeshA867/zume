import re
from datetime import datetime
from typing import Dict, List, Set, Tuple

from jd_analyzer import (
    analyze_job_description_local,
    canonicalize_skill,
    extract_canonical_skills,
)
from models import (
    ATSCheck,
    CandidateProfile,
    MatchGapReport,
    SkillMatch,
)

MONTH_MAP = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

DATE_TOKEN_RE = re.compile(
    r"(?:"
    r"(?P<mon>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"\s+(?P<myear>(?:19|20)\d{2})|"
    r"(?P<num_m>\d{1,2})/(?P<num_y>(?:19|20)\d{2})|"
    r"(?P<year>(?:19|20)\d{2})|"
    r"(?P<present>present|current|now)"
    r")",
    re.IGNORECASE,
)


def _parse_month_point(match: re.Match[str], is_end: bool) -> int:
    """Convert a matched date token into total months since year 0."""
    now = datetime.now()
    if match.group("present"):
        return now.year * 12 + now.month
    if match.group("myear"):
        year = int(match.group("myear"))
        mon = MONTH_MAP[match.group("mon").lower()]
        return year * 12 + mon
    if match.group("num_y"):
        year = int(match.group("num_y"))
        mon = max(1, min(12, int(match.group("num_m"))))
        return year * 12 + mon
    year = int(match.group("year"))
    return year * 12 + (12 if is_end else 1)


def estimate_experience_years(profile: CandidateProfile) -> float:
    """Estimate total non-overlapping years of work experience from duration strings."""
    intervals: List[Tuple[int, int]] = []
    for exp in profile.experience:
        dur = (exp.duration or "").strip()
        if not dur:
            continue
        matches = list(DATE_TOKEN_RE.finditer(dur))
        if len(matches) >= 2:
            start_m = _parse_month_point(matches[0], is_end=False)
            end_m = _parse_month_point(matches[1], is_end=True)
            if end_m >= start_m:
                intervals.append((start_m, max(start_m + 1, end_m)))
        else:
            yr_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?", dur, re.IGNORECASE)
            if yr_match:
                months = int(float(yr_match.group(1)) * 12)
                intervals.append((0, months))

    if not intervals:
        return 0.0

    # Merge overlapping date intervals (keep synthetic 0-based durations separate if mixed)
    intervals.sort()
    merged: List[Tuple[int, int]] = [intervals[0]]
    for start, end in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))

    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12.0, 1)


def collect_candidate_skill_evidence(profile: CandidateProfile) -> Dict[str, List[str]]:
    """Build a mapping canonical_skill -> list of evidence locations in the profile."""
    evidence: Dict[str, List[str]] = {}

    def record(skill: str, location: str) -> None:
        canon = canonicalize_skill(skill)
        if not canon:
            return
        locs = evidence.setdefault(canon, [])
        if location not in locs:
            locs.append(location)

    for raw_skill in profile.skills:
        canon = canonicalize_skill(raw_skill)
        record(canon, "Skills")
        for extra in extract_canonical_skills(raw_skill):
            record(extra, "Skills")

    if profile.summary:
        for s in extract_canonical_skills(profile.summary):
            record(s, "Summary")

    for exp in profile.experience:
        label = f"Experience: {exp.position or exp.company or exp.id}".strip()
        exp_text = "\n".join([exp.position, exp.company, *exp.bullets])
        for s in extract_canonical_skills(exp_text):
            record(s, label)

    for proj in profile.projects:
        label = f"Project: {proj.name or proj.id}".strip()
        for tech in proj.technologies:
            record(canonicalize_skill(tech), label)
        proj_text = "\n".join([proj.name, *proj.technologies, *proj.bullets])
        for s in extract_canonical_skills(proj_text):
            record(s, label)

    for cert in profile.certifications:
        cert_text = f"{cert.name} {cert.issuer}"
        for s in extract_canonical_skills(cert_text):
            record(s, f"Certification: {cert.name}")

    return evidence


def _check_education_alignment(profile: CandidateProfile, edu_req: str) -> str:
    if not edu_req:
        return "not_specified"
    if not profile.education:
        return "not_met"

    edu_blob = " ".join(
        f"{e.degree} {e.field} {e.institution}" for e in profile.education
    ).lower()
    has_phd = bool(re.search(r"\b(?:phd|ph\.d|doctorate)\b", edu_blob))
    has_masters = has_phd or bool(
        re.search(r"\b(?:master|m\.s\.?|m\.sc|m\.a\.?|mba|m\.tech|m\.e\.)\b", edu_blob)
    )
    has_bachelors = has_masters or bool(
        re.search(r"\b(?:bachelor|b\.s\.?|b\.sc|b\.a\.?|b\.tech|b\.e\.)\b", edu_blob)
    )

    req_low = edu_req.lower()
    if "phd" in req_low:
        return "met" if has_phd else "not_met"
    if "master" in req_low:
        return "met" if has_masters else "not_met"
    if "bachelor" in req_low:
        return "met" if has_bachelors else "not_met"
    return "met"


def _run_ats_checks(profile: CandidateProfile) -> List[ATSCheck]:
    has_contact = bool(
        profile.personal.name.strip()
        and (profile.personal.email.strip() or profile.personal.phone.strip())
    )
    has_summary = len(profile.summary.strip()) >= 20

    all_bullets = [b for e in profile.experience for b in e.bullets] + [
        b for p in profile.projects for b in p.bullets
    ]
    quantified_count = sum(
        1
        for b in all_bullets
        if re.search(r"(?:\d+%|\$[\d,.]+|\b\d+(?:\.\d+)?[xX+KMB]\b|\b\d{2,}\b)", b)
    )
    has_quantified = quantified_count >= 2

    has_exp_bullets = bool(
        profile.experience and all(len(e.bullets) > 0 for e in profile.experience)
    )
    has_skills = len(profile.skills) >= 3

    return [
        ATSCheck(
            id="contact_info",
            label="Contact Information Complete",
            passed=has_contact,
            detail=(
                "Name and direct contact details present."
                if has_contact
                else "Add your full name and email or phone number."
            ),
        ),
        ATSCheck(
            id="summary_present",
            label="Professional Summary",
            passed=has_summary,
            detail=(
                "Summary section is populated."
                if has_summary
                else "Add a concise 2-3 sentence summary aligned to the target role."
            ),
        ),
        ATSCheck(
            id="quantified_impact",
            label="Quantified Impact",
            passed=has_quantified,
            detail=(
                f"Found {quantified_count} bullet(s) with measurable metrics."
                if has_quantified
                else f"Found {quantified_count} quantified bullet(s); aim for at least 2 real metrics if available."
            ),
        ),
        ATSCheck(
            id="experience_bullets",
            label="Experience Bullet Coverage",
            passed=has_exp_bullets,
            detail=(
                "Each experience entry includes accomplishment bullets."
                if has_exp_bullets
                else "Add bullet points describing real work done in each role."
            ),
        ),
        ATSCheck(
            id="skills_populated",
            label="Skills Section",
            passed=has_skills,
            detail=(
                f"{len(profile.skills)} skills listed."
                if has_skills
                else "List at least 3 verified skills."
            ),
        ),
    ]


def match_profile_to_jd(
    profile: CandidateProfile, job_description: str
) -> MatchGapReport:
    """Compute live match and gap report locally with zero Gemini API calls."""
    jd = analyze_job_description_local(job_description)
    evidence = collect_candidate_skill_evidence(profile)
    evidence_lower: Dict[str, str] = {k.lower(): k for k in evidence}

    def resolve_match(skill: str) -> List[str]:
        if skill in evidence:
            return evidence[skill]
        canon = canonicalize_skill(skill)
        if canon in evidence:
            return evidence[canon]
        if skill.lower() in evidence_lower:
            return evidence[evidence_lower[skill.lower()]]
        return []

    matched_req: List[SkillMatch] = []
    missing_req: List[str] = []
    for skill in jd.required_skills:
        locs = resolve_match(skill)
        if locs:
            matched_req.append(SkillMatch(skill=skill, evidence_locations=locs))
        else:
            missing_req.append(skill)

    matched_pref: List[SkillMatch] = []
    missing_pref: List[str] = []
    for skill in jd.preferred_skills:
        locs = resolve_match(skill)
        if locs:
            matched_pref.append(SkillMatch(skill=skill, evidence_locations=locs))
        else:
            missing_pref.append(skill)

    req_ratio = (
        len(matched_req) / len(jd.required_skills) if jd.required_skills else 1.0
    )
    pref_ratio = (
        len(matched_pref) / len(jd.preferred_skills) if jd.preferred_skills else 1.0
    )

    est_years = estimate_experience_years(profile)
    if jd.min_years_experience is None:
        exp_alignment = "not_specified"
        exp_score = 1.0 if profile.experience else 0.5
    elif est_years >= jd.min_years_experience:
        exp_alignment = "strong"
        exp_score = 1.0
    elif est_years >= jd.min_years_experience * 0.6:
        exp_alignment = "partial"
        exp_score = est_years / jd.min_years_experience
    else:
        exp_alignment = "gap"
        exp_score = est_years / jd.min_years_experience if jd.min_years_experience else 0.0

    edu_alignment = _check_education_alignment(profile, jd.education_requirement)
    edu_score = 1.0 if edu_alignment in ("met", "not_specified") else 0.3

    ats_checks = _run_ats_checks(profile)
    ats_score = (
        sum(1 for c in ats_checks if c.passed) / len(ats_checks) if ats_checks else 1.0
    )

    # Redistribute preferred weight to required when JD lists no preferred skills
    if jd.preferred_skills:
        raw_score = (
            req_ratio * 55.0
            + pref_ratio * 15.0
            + exp_score * 15.0
            + ((edu_score + ats_score) / 2.0) * 15.0
        )
    else:
        raw_score = (
            req_ratio * 70.0
            + exp_score * 15.0
            + ((edu_score + ats_score) / 2.0) * 15.0
        )

    overall_score = round(min(100.0, max(0.0, raw_score)), 1)

    req_total = len(jd.required_skills)
    if req_total > 0:
        summary = (
            f"Matched {len(matched_req)} of {req_total} required skills "
            f"({round(req_ratio * 100)}%)."
        )
        if missing_req:
            summary += f" Gaps to verify or keep off-resume: {', '.join(missing_req[:5])}."
    else:
        summary = "No explicit technical skill keywords detected in the job description."

    return MatchGapReport(
        overall_score=overall_score,
        required_match_ratio=round(req_ratio, 3),
        matched_required_skills=matched_req,
        missing_required_skills=missing_req,
        matched_preferred_skills=matched_pref,
        missing_preferred_skills=missing_pref,
        estimated_years_experience=est_years,
        experience_alignment=exp_alignment,
        education_alignment=edu_alignment,
        ats_checks=ats_checks,
        summary=summary,
        jd_analysis=jd,
    )
