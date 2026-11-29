from fastapi.testclient import TestClient
import pytest

from gemini_tailor import (
    GeminiTailorPayload,
    GeminiTailorService,
    TailoredExperienceBullets,
)
import main as main_module
from models import (
    CandidateProfile,
    ExperienceEntry,
    PersonalInfo,
    TailorResumeRequest,
)
from storage import PostgresStore, RedisTailorCache


@pytest.fixture
def client():
    with TestClient(main_module.app) as c:
        yield c


def _sample_profile() -> CandidateProfile:
    return CandidateProfile(
        personal=PersonalInfo(
            name="Test Candidate",
            headline="DevOps Engineer",
            email="test@example.com",
        ),
        summary="DevOps engineer experienced in AWS and Docker.",
        experience=[
            ExperienceEntry(
                id="exp-1",
                position="DevOps Engineer",
                company="CloudCo",
                duration="2023 - Present",
                bullets=["Automated CI/CD pipelines with GitHub Actions and Docker"],
            )
        ],
        skills=["AWS", "Docker", "GitHub Actions", "Python"],
    )


def test_redis_restart_proof_cache():
    cache_a = RedisTailorCache(key_prefix="zume:test:")
    if not cache_a.ping():
        pytest.skip("Redis container not running")

    calls = {"count": 0}

    def counting_gen(prompt: str, model_name: str) -> GeminiTailorPayload:
        calls["count"] += 1
        return GeminiTailorPayload(
            summary="DevOps engineer focused on AWS, Docker, and GitHub Actions.",
            experience=[
                TailoredExperienceBullets(
                    id="exp-1",
                    bullets=["Automated CI/CD pipelines using GitHub Actions and Docker"],
                )
            ],
            skills=["AWS", "Docker", "GitHub Actions", "Python"],
            changes=[],
        )

    req = TailorResumeRequest(
        profile=_sample_profile(),
        job_description="Looking for a DevOps Engineer with AWS and Docker experience.",
    )
    service_1 = GeminiTailorService(generator=counting_gen, cache=cache_a)
    cache_key = service_1._compute_cache_key(req)
    cache_a.delete(cache_key)

    try:
        first = service_1.tailor(req)
        assert first.cached is False
        assert calls["count"] == 1

        # Simulate a fresh backend process with a new service & cache instance
        cache_b = RedisTailorCache(key_prefix="zume:test:")
        service_2 = GeminiTailorService(generator=counting_gen, cache=cache_b)
        second = service_2.tailor(req)
        assert second.cached is True
        assert calls["count"] == 1
        assert second.tailored_profile.summary == first.tailored_profile.summary
    finally:
        cache_a.delete(cache_key)


def test_postgres_profiles_and_applications_crud(client):
    store = PostgresStore()
    if not store.ping():
        pytest.skip("PostgreSQL container not running")

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["postgres"] == "connected"
    assert health_resp.json()["redis"] == "connected"

    profile = _sample_profile()
    created_profile_id = None
    created_app_id = None

    try:
        # 1. Save & fetch base profile
        save_p = client.post(
            "/api/profiles",
            json={"label": "Test DevOps Profile", "profile": profile.model_dump(mode="json")},
        )
        assert save_p.status_code == 200
        p_data = save_p.json()
        created_profile_id = p_data["id"]
        assert p_data["label"] == "Test DevOps Profile"
        assert p_data["candidate_name"] == "Test Candidate"

        list_p = client.get("/api/profiles")
        assert list_p.status_code == 200
        assert any(item["id"] == created_profile_id for item in list_p.json())

        get_p = client.get(f"/api/profiles/{created_profile_id}")
        assert get_p.status_code == 200
        assert get_p.json()["profile"]["personal"]["email"] == "test@example.com"

        # 2. Tailor (mocked) & save application to Postgres
        svc = GeminiTailorService(
            generator=lambda prompt, model: GeminiTailorPayload(
                summary="DevOps engineer with AWS and Docker expertise.",
                experience=[],
                skills=["AWS", "Docker", "GitHub Actions", "Python"],
                changes=[],
            ),
            cache=RedisTailorCache(key_prefix="zume:test_app:"),
        )
        tailor_resp = svc.tailor(
            TailorResumeRequest(
                profile=profile,
                job_description="Senior DevOps Engineer requiring AWS and Docker.",
            )
        )

        save_app = client.post(
            "/api/applications",
            json={
                "role_title": "Senior DevOps Engineer",
                "company_hint": "TestCorp",
                "job_description": "Senior DevOps Engineer requiring AWS and Docker.",
                "base_profile": profile.model_dump(mode="json"),
                "tailor_response": tailor_resp.model_dump(mode="json"),
            },
        )
        assert save_app.status_code == 200
        app_data = save_app.json()
        created_app_id = app_data["id"]
        assert app_data["role_title"] == "Senior DevOps Engineer"
        assert app_data["company_hint"] == "TestCorp"

        list_app = client.get("/api/applications")
        assert list_app.status_code == 200
        assert any(item["id"] == created_app_id for item in list_app.json())

        get_app = client.get(f"/api/applications/{created_app_id}")
        assert get_app.status_code == 200
        assert get_app.json()["tailor_response"]["tailored_profile"]["personal"]["name"] == "Test Candidate"
    finally:
        if created_profile_id:
            client.delete(f"/api/profiles/{created_profile_id}")
        if created_app_id:
            client.delete(f"/api/applications/{created_app_id}")
