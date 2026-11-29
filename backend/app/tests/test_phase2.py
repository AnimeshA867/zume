import os

from fastapi.testclient import TestClient
import pytest

from gemini_tailor import (
    GeminiTailorPayload,
    GeminiTailorService,
    TailoredExperienceBullets,
)
from jd_analyzer import analyze_job_description_local
import main as main_module
from match_engine import match_profile_to_jd
from models import (
    CandidateProfile,
    EducationEntry,
    ExperienceEntry,
    PersonalInfo,
    TailorChange,
    TailorResumeRequest,
)
from storage import RedisTailorCache


@pytest.fixture
def client():
    with TestClient(main_module.app) as c:
        yield c


def _sample_profile() -> CandidateProfile:
    return CandidateProfile(
        personal=PersonalInfo(
            name="Maya Lin",
            headline="Backend Software Engineer",
            email="maya.lin@example.com",
            phone="(555) 123-4567",
            location="Austin, TX",
        ),
        summary="Backend engineer with 4 years building Python APIs and relational data pipelines.",
        experience=[
            ExperienceEntry(
                id="exp-1",
                position="Backend Engineer",
                company="CloudScale LLC",
                location="Austin, TX",
                duration="Jan 2021 - Present",
                bullets=[
                    "Built Python FastAPI services handling 1M daily requests on Postgres",
                    "Containerized backend workers with Docker, reducing deploy time by 40%",
                ],
            )
        ],
        education=[
            EducationEntry(
                id="edu-1",
                institution="UT Austin",
                degree="B.S.",
                field="Computer Science",
                duration="2016 - 2020",
                gpa="3.8/4.0",
            )
        ],
        skills=["Python", "FastAPI", "Postgres", "Docker", "Git"],
    )


SAMPLE_JD = """Senior Backend Engineer

Responsibilities:
- Design and scale high-throughput REST APIs and background workers
- Partner with infrastructure teams to maintain reliable deployments

Requirements:
- 5+ years of backend engineering experience
- Strong proficiency in Python, FastAPI, PostgreSQL, and Docker
- Experience with Kubernetes (K8s) and Go
- Bachelor's degree in Computer Science or equivalent

Nice to have:
- Experience with React.js or Redis
- Knowledge of Rust is going to be a good bonus
"""


def test_jd_analyzer_sections_and_aliases():
    analysis = analyze_job_description_local(SAMPLE_JD)

    assert analysis.role_title == "Senior Backend Engineer"
    assert analysis.min_years_experience == 5
    assert analysis.education_requirement == "Bachelor's degree"

    # Required skills canonicalized cleanly
    for expected in ("Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "Go"):
        assert expected in analysis.required_skills

    # Preferred skills separated and canonicalized
    assert "React" in analysis.preferred_skills
    assert "Redis" in analysis.preferred_skills
    assert "Rust" in analysis.preferred_skills

    # Ensure ordinary words like "going" / "good" don't trigger Go when tested alone
    prose_only = analyze_job_description_local(
        "We are going to build a good product with Python and React.js."
    )
    assert "Go" not in prose_only.required_skills
    assert "Python" in prose_only.required_skills
    assert "React" in prose_only.required_skills


def test_match_engine_evidence_and_gaps(client):
    profile = _sample_profile()
    report = match_profile_to_jd(profile, SAMPLE_JD)

    matched_req_names = {m.skill: m.evidence_locations for m in report.matched_required_skills}
    # 'Postgres' in profile matches 'PostgreSQL' in JD via canonical alias
    assert "PostgreSQL" in matched_req_names
    assert "Python" in matched_req_names
    assert "FastAPI" in matched_req_names
    assert "Docker" in matched_req_names

    # Missing required skills reported honestly
    assert "Kubernetes" in report.missing_required_skills
    assert "Go" in report.missing_required_skills

    assert report.estimated_years_experience >= 4.0
    assert report.education_alignment == "met"
    assert any(c.id == "quantified_impact" and c.passed for c in report.ats_checks)
    assert 0.0 <= report.overall_score <= 100.0

    # Verify HTTP API endpoints
    jd_resp = client.post("/api/analyze-jd", json={"job_description": SAMPLE_JD})
    assert jd_resp.status_code == 200
    assert "PostgreSQL" in jd_resp.json()["required_skills"]

    match_resp = client.post(
        "/api/match-profile-jd",
        json={
            "profile": profile.model_dump(mode="json"),
            "job_description": SAMPLE_JD,
        },
    )
    assert match_resp.status_code == 200
    assert "Kubernetes" in match_resp.json()["missing_required_skills"]


def test_verifier_blocks_hallucinated_skills_and_flags_leaks():
    profile = _sample_profile()

    def adversarial_mock(prompt: str, model_name: str) -> GeminiTailorPayload:
        return GeminiTailorPayload(
            summary="Backend engineer experienced in Python, FastAPI, and Kubernetes.",
            experience=[
                TailoredExperienceBullets(
                    id="exp-1",
                    bullets=[
                        "Architected Python FastAPI microservices and Rust pipelines improving uptime to 99%",
                    ],
                )
            ],
            # Intentionally try to smuggle unverified 'Kubernetes' into skills
            skills=["Python", "FastAPI", "Kubernetes", "Docker"],
            changes=[
                TailorChange(
                    section="skills",
                    reason="Prioritized backend skills",
                    before="Python, FastAPI, Postgres, Docker, Git",
                    after="Python, FastAPI, Docker",
                )
            ],
        )

    service = GeminiTailorService(
        generator=adversarial_mock, cache=RedisTailorCache(enabled=False)
    )
    res = service.tailor(
        TailorResumeRequest(profile=profile, job_description=SAMPLE_JD)
    )

    # Hallucinated skill stripped automatically
    assert "Kubernetes" not in res.tailored_profile.skills
    assert "Kubernetes" in res.verification.blocked_additions

    # Missing JD skill leaks and invented numeric metric flagged
    assert res.verification.passed is False
    warnings_text = " ".join(res.verification.warnings)
    assert "Rust" in warnings_text or "Kubernetes" in warnings_text
    assert "99%" in warnings_text

    # Immutable fields remain 100% untouched
    assert res.tailored_profile.personal == profile.personal
    assert res.tailored_profile.experience[0].company == "CloudScale LLC"
    assert res.tailored_profile.experience[0].duration == "Jan 2021 - Present"
    assert res.tailored_profile.education == profile.education


def test_tailor_cache_prevents_duplicate_gemini_calls():
    profile = _sample_profile()
    calls = {"count": 0}

    def counting_mock(prompt: str, model_name: str) -> GeminiTailorPayload:
        calls["count"] += 1
        return GeminiTailorPayload(
            summary="Backend engineer with 4 years building Python FastAPI APIs and Dockerized services.",
            experience=[
                TailoredExperienceBullets(
                    id="exp-1",
                    bullets=[
                        "Built Python FastAPI services handling 1M daily requests on Postgres",
                        "Containerized backend workers with Docker, reducing deploy time by 40%",
                    ],
                )
            ],
            skills=["Python", "FastAPI", "Postgres", "Docker", "Git"],
            changes=[],
        )

    service = GeminiTailorService(
        generator=counting_mock, cache=RedisTailorCache(enabled=False)
    )
    req = TailorResumeRequest(profile=profile, job_description=SAMPLE_JD)

    first = service.tailor(req)
    assert first.cached is False
    assert calls["count"] == 1
    assert first.verification.passed is True

    second = service.tailor(req)
    assert second.cached is True
    assert calls["count"] == 1

    refreshed = service.tailor(
        TailorResumeRequest(
            profile=profile, job_description=SAMPLE_JD, force_refresh=True
        )
    )
    assert refreshed.cached is False
    assert calls["count"] == 2


def test_api_tailor_resume_with_mocked_service(client, monkeypatch):
    def fake_gen(prompt: str, model_name: str) -> GeminiTailorPayload:
        return GeminiTailorPayload(
            summary="Backend software engineer skilled in Python, FastAPI, Postgres, and Docker.",
            experience=[
                TailoredExperienceBullets(
                    id="exp-1",
                    bullets=[
                        "Engineered FastAPI APIs on Postgres serving 1M daily requests",
                    ],
                )
            ],
            skills=["Python", "FastAPI", "Postgres", "Docker"],
            changes=[
                TailorChange(
                    section="summary",
                    reason="Aligned summary with backend FastAPI role",
                    before="Backend engineer...",
                    after="Backend software engineer...",
                )
            ],
        )

    monkeypatch.setattr(
        main_module,
        "tailor_service",
        GeminiTailorService(generator=fake_gen, cache=RedisTailorCache(enabled=False)),
    )
    resp = client.post(
        "/api/tailor-resume",
        json={
            "profile": _sample_profile().model_dump(mode="json"),
            "job_description": SAMPLE_JD,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["verification"]["passed"] is True
    assert data["cached"] is False
    assert "Kubernetes" in data["after_match"]["missing_required_skills"]


@pytest.mark.skipif(
    not os.getenv("RUN_LIVE_GEMINI_TESTS"),
    reason="Set RUN_LIVE_GEMINI_TESTS=1 to run the single live Gemini free-tier test.",
)
def test_live_gemini_tailoring_grounded():
    profile = _sample_profile()
    live_jd = """Senior Python Backend Engineer

Requirements:
- 4+ years of backend engineering experience
- Strong expertise in Python, FastAPI, PostgreSQL, and Docker
- Production experience with Kubernetes and Rust required
"""
    service = GeminiTailorService()
    res = service.tailor(
        TailorResumeRequest(profile=profile, job_description=live_jd)
    )

    assert len(res.changes) >= 1
    assert res.tailored_profile.personal == profile.personal
    assert res.tailored_profile.experience[0].company == "CloudScale LLC"
    lowered_skills = {s.lower() for s in res.tailored_profile.skills}
    assert "kubernetes" not in lowered_skills
    assert "rust" not in lowered_skills
    assert "Kubernetes" in res.after_match.missing_required_skills
    assert "Rust" in res.after_match.missing_required_skills
