import os

from fastapi.testclient import TestClient
import pytest

from gemini_parse_verifier import (
    GeminiParseAuditPayload,
    GeminiParseVerifier,
    RedisParseCache,
)
import main as main_module
from models import (
    CandidateProfile,
    ExperienceEntry,
    PersonalInfo,
)


@pytest.fixture
def client():
    with TestClient(main_module.app) as c:
        yield c


RAW_SAMPLE = """Animesh Acharya
DevOps Engineer | Location: Godawari-4, Lalitpur, Nepal | Phone: +977-9763625824 |
Email: animeshacharya867@gmail.com
Portfolio: animeshacharya.com.np | GitHub: github.com/AnimeshA867

Technical Skills
AWS, Docker, GitHub Actions (CI/CD), Kubernetes

Employment History
Software Engineer | EqualByte Pvt. Ltd., Greater Lucknow (Contract-Remote)
Dec 2025 — March 2026
- Deliver performance-focused features and clean tested code.
"""


def test_verifier_marks_accurate_parse_verified():
    local = CandidateProfile(
        personal=PersonalInfo(
            name="Animesh Acharya",
            headline="DevOps Engineer",
            email="animeshacharya867@gmail.com",
            phone="+977 976-3625824",
            location="Godawari-4, Lalitpur, Nepal",
            github="github.com/AnimeshA867",
            website="animeshacharya.com.np",
        ),
        experience=[
            ExperienceEntry(
                id="exp-1",
                position="Software Engineer",
                company="EqualByte Pvt. Ltd.",
                location="Greater Lucknow (Contract-Remote)",
                duration="Dec 2025 — March 2026",
                bullets=["Deliver performance-focused features and clean tested code."],
            )
        ],
        skills=["AWS", "Docker", "GitHub Actions (CI/CD)", "Kubernetes"],
    )

    verifier = GeminiParseVerifier(
        generator=lambda prompt, model: GeminiParseAuditPayload(
            is_accurate=True,
            issues_found=[],
            corrected_profile=local,
        ),
        cache=RedisParseCache(enabled=False),
    )

    res = verifier.verify_and_correct(RAW_SAMPLE, local)
    assert res.verification.status == "verified"
    assert res.verification.is_accurate is True
    assert res.verification.issues_found == []
    assert res.profile == local


def test_verifier_corrects_broken_parse_and_blocks_ungrounded_contact():
    broken_local = CandidateProfile(
        personal=PersonalInfo(name="Animesh Acharya"),
        experience=[],
        skills=[],
    )

    fixed_with_hallucinated_linkedin = CandidateProfile(
        personal=PersonalInfo(
            name="Animesh Acharya",
            headline="DevOps Engineer",
            email="animeshacharya867@gmail.com",
            linkedin="linkedin.com/in/invented-handle",
            github="github.com/AnimeshA867",
            website="animeshacharya.com.np",
        ),
        experience=[
            ExperienceEntry(
                id="",
                position="Software Engineer",
                company="EqualByte Pvt. Ltd.",
                location="Greater Lucknow (Contract-Remote)",
                duration="Dec 2025 — March 2026",
                bullets=["Deliver performance-focused features and clean tested code."],
            )
        ],
        skills=["AWS", "Docker", "GitHub Actions (CI/CD)", "Kubernetes"],
    )

    verifier = GeminiParseVerifier(
        generator=lambda prompt, model: GeminiParseAuditPayload(
            is_accurate=False,
            issues_found=["Missing experience and skills in local parse"],
            corrected_profile=fixed_with_hallucinated_linkedin,
        ),
        cache=RedisParseCache(enabled=False),
    )

    res = verifier.verify_and_correct(RAW_SAMPLE, broken_local)
    assert res.verification.status == "corrected"
    assert res.verification.is_accurate is False
    # Valid missing fields restored
    assert res.profile.personal.email == "animeshacharya867@gmail.com"
    assert res.profile.personal.github == "github.com/AnimeshA867"
    assert len(res.profile.experience) == 1
    assert res.profile.experience[0].id == "exp-1"
    assert "Kubernetes" in res.profile.skills
    # Invented LinkedIn not in raw_text was reverted
    assert res.profile.personal.linkedin == ""
    assert any("Reverted ungrounded linkedin" in msg for msg in res.verification.issues_found)


def test_verifier_uses_redis_cache_on_repeat():
    local = CandidateProfile(
        personal=PersonalInfo(name="Animesh Acharya", email="animeshacharya867@gmail.com"),
        skills=["AWS"],
    )
    calls = {"count": 0}

    def counting_gen(prompt: str, model: str) -> GeminiParseAuditPayload:
        calls["count"] += 1
        return GeminiParseAuditPayload(
            is_accurate=True,
            issues_found=[],
            corrected_profile=local,
        )

    cache_a = RedisParseCache(key_prefix="zume:test_pv:")
    verifier_1 = GeminiParseVerifier(generator=counting_gen, cache=cache_a)
    key = verifier_1._compute_cache_key(RAW_SAMPLE, local)
    cache_a.delete(key)

    try:
        first = verifier_1.verify_and_correct(RAW_SAMPLE, local)
        assert first.verification.cached is False
        assert calls["count"] == 1

        verifier_2 = GeminiParseVerifier(
            generator=counting_gen,
            cache=RedisParseCache(key_prefix="zume:test_pv:"),
        )
        second = verifier_2.verify_and_correct(RAW_SAMPLE, local)
        assert second.verification.cached is True
        assert calls["count"] == 1
    finally:
        cache_a.delete(key)


def test_parse_resume_endpoint_with_verify_flag(client, monkeypatch):
    def fake_gen(prompt: str, model: str) -> GeminiParseAuditPayload:
        return GeminiParseAuditPayload(
            is_accurate=False,
            issues_found=["Added missing headline from header"],
            corrected_profile=CandidateProfile(
                personal=PersonalInfo(
                    name="Jane Smith",
                    headline="Python Engineer",
                    email="jane@example.com",
                ),
                skills=["Python"],
            ),
        )

    monkeypatch.setattr(
        main_module,
        "parse_verifier",
        GeminiParseVerifier(generator=fake_gen, cache=RedisParseCache(enabled=False)),
    )

    txt = "Jane Smith\nPython Engineer\njane@example.com\n\nSkills\nPython\n"
    resp = client.post(
        "/api/parse-resume?verify_with_gemini=true",
        files={"file": ("jane.txt", txt.encode("utf-8"), "text/plain")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ai_verification"]["status"] == "corrected"
    assert data["profile"]["personal"]["headline"] == "Python Engineer"


@pytest.mark.skipif(
    not os.getenv("RUN_LIVE_GEMINI_TESTS"),
    reason="Set RUN_LIVE_GEMINI_TESTS=1 to run the live Gemini parse verification smoke test.",
)
def test_live_gemini_parse_verification():
    broken_local = CandidateProfile(
        personal=PersonalInfo(name="Animesh Acharya"),
        experience=[],
        skills=[],
    )
    verifier = GeminiParseVerifier(cache=RedisParseCache(enabled=False))
    res = verifier.verify_and_correct(RAW_SAMPLE, broken_local)

    assert res.verification.status == "corrected"
    assert res.verification.is_accurate is False
    assert res.profile.personal.email == "animeshacharya867@gmail.com"
    assert len(res.profile.experience) == 1
    assert res.profile.experience[0].company == "EqualByte Pvt. Ltd."
    assert "Docker" in res.profile.skills
