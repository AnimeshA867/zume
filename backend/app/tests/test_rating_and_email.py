from fastapi.testclient import TestClient
import pytest

from jd_analyzer import analyze_job_description_local
import main as main_module
from models import (
    CandidateProfile,
    ExperienceEntry,
    PersonalInfo,
)
from resume_rater import (
    GeminiCritiquePayload,
    GeminiResumeRater,
    RedisRatingCache,
    rate_resume_local,
)


@pytest.fixture
def client():
    with TestClient(main_module.app) as c:
        yield c


def _strong_profile() -> CandidateProfile:
    return CandidateProfile(
        personal=PersonalInfo(
            name="Animesh Acharya",
            headline="DevOps Engineer",
            email="animesh@example.com",
            phone="+977-9763625824",
            location="Lalitpur, Nepal",
            github="github.com/AnimeshA867",
            website="animeshacharya.com.np",
        ),
        summary="DevOps engineer experienced in automating AWS infrastructure, Docker containers, and CI/CD pipelines.",
        experience=[
            ExperienceEntry(
                id="exp-1",
                position="Software Engineer",
                company="EqualByte Pvt. Ltd.",
                duration="Dec 2025 - Present",
                bullets=[
                    "Engineered multi-stage Docker builds reducing image size by 45% across 6 services",
                    "Automated CI/CD deployment workflows with GitHub Actions cutting release time by 35%",
                ],
            )
        ],
        skills=["AWS", "Docker", "GitHub Actions", "Terraform", "Python"],
    )


def test_jd_extracts_and_prioritizes_hiring_emails():
    jd = """Company: Northstar Cloud
Role: DevOps Engineer

Requirements:
- Experience with AWS, Docker, and Terraform

How to Apply:
Send questions to info@northstar.io or submit your resume to Careers@Northstar.io or hiring-team@northstar.io.
Duplicate check: careers@northstar.io
"""
    analysis = analyze_job_description_local(jd)
    assert analysis.company_name == "Northstar Cloud"
    assert len(analysis.contact_emails) == 3
    # Hiring-focused addresses prioritized before generic info@
    assert analysis.contact_emails[0].lower() in ("careers@northstar.io", "hiring-team@northstar.io")
    assert analysis.contact_emails[-1].lower() == "info@northstar.io"


def test_local_resume_rating_distinguishes_strong_vs_sparse():
    jd = "DevOps Engineer requiring AWS, Docker, Terraform, and GitHub Actions. Apply at jobs@cloud.dev."
    strong = rate_resume_local(_strong_profile(), jd)
    sparse = rate_resume_local(
        CandidateProfile(
            personal=PersonalInfo(name="Alex"),
            experience=[
                ExperienceEntry(
                    id="exp-1",
                    position="Intern",
                    company="Co",
                    bullets=["Responsible for doing various tasks around the office and helping with stuff"],
                )
            ],
        ),
        jd,
    )

    assert strong.overall_score > sparse.overall_score + 30
    assert len(strong.categories) == 5
    assert strong.grade in ("A+", "A", "A-", "B+")
    assert len(strong.strengths) >= 1

    # Works cleanly without JD (4 core categories scaled to 100)
    no_jd = rate_resume_local(_strong_profile(), "")
    assert len(no_jd.categories) == 4
    assert no_jd.overall_score >= 70.0


def test_ai_recruiter_critique_caches_in_redis_and_api_works(client, monkeypatch):
    calls = {"count": 0}

    def fake_critique(prompt: str, model: str) -> GeminiCritiquePayload:
        calls["count"] += 1
        return GeminiCritiquePayload(
            verdict="Strong DevOps profile with concrete Docker and CI/CD impact.",
            top_strengths=["Clear 45% and 35% measurable improvements"],
            priority_fixes=["Add Terraform usage details inside a project or role bullet if applicable."],
        )

    cache_a = RedisRatingCache(key_prefix="zume:test_rating:")
    rater_1 = GeminiResumeRater(generator=fake_critique, cache=cache_a)
    profile = _strong_profile()
    jd = "DevOps Engineer requiring AWS, Docker, Terraform"
    cache_key = rater_1._compute_cache_key(profile, jd)
    cache_a.delete(cache_key)

    try:
        res1 = rater_1.rate(profile, jd, include_ai_critique=True)
        assert res1.ai_critique is not None
        assert res1.ai_critique.cached is False
        assert calls["count"] == 1

        # Second service sharing Redis hits cache with 0 AI calls
        rater_2 = GeminiResumeRater(
            generator=fake_critique,
            cache=RedisRatingCache(key_prefix="zume:test_rating:"),
        )
        res2 = rater_2.rate(profile, jd, include_ai_critique=True)
        assert res2.ai_critique is not None
        assert res2.ai_critique.cached is True
        assert calls["count"] == 1

        # Verify FastAPI route POST /api/rate-resume
        monkeypatch.setattr(main_module, "resume_rater", rater_2)
        api_resp = client.post(
            "/api/rate-resume",
            json={
                "profile": profile.model_dump(mode="json"),
                "job_description": jd,
                "include_ai_critique": True,
            },
        )
        assert api_resp.status_code == 200
        data = api_resp.json()
        assert data["overall_score"] > 70
        assert data["ai_critique"]["verdict"].startswith("Strong DevOps profile")
    finally:
        cache_a.delete(cache_key)
