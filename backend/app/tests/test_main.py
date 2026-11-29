import pytest
from fastapi.testclient import TestClient
from main import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_home_route(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Resume Analysis API"}


def test_about_route(client):
    response = client.get("/about")
    assert response.status_code == 200
    assert "extracts key information" in response.json()["message"]


def test_health_route(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert isinstance(data["gemini_configured"], bool)


def test_validate_resume_rejects_non_pdf(client):
    response = client.post(
        "/validate_resume",
        files={"file": ("resume.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is False
    assert len(data["errors"]) > 0


def test_validate_resume_accepts_pdf(client):
    response = client.post(
        "/validate_resume",
        files={"file": ("resume.pdf", b"%PDF-1.4\n%%EOF\n", "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert data["errors"] == []


def test_analyze_job_description(client):
    job_description = (
        "We are looking for a software engineer with experience in Python and Docker."
    )
    response = client.post(
        "/analyze_job_description",
        params={"job_description": job_description},
    )
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data
    lowered = [s.lower() for s in data["skills"]]
    assert "python" in lowered
    assert "docker" in lowered
