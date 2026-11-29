import io
from typing import List

import docx
import pytest
from fastapi.testclient import TestClient

from main import app
from resume_parser import ResumeParser


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_bytes(lines: List[str]) -> bytes:
    """Construct a minimal valid PDF 1.4 containing the given text lines."""
    stream_ops = ["BT", "/F1 10 Tf", "50 760 Td", "13 TL"]
    for idx, line in enumerate(lines):
        escaped = _escape_pdf_text(line)
        if idx == 0:
            stream_ops.append(f"({escaped}) Tj")
        else:
            stream_ops.append(f"T* ({escaped}) Tj")
    stream_ops.append("ET")
    stream_bytes = "\n".join(stream_ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources 4 0 R /MediaBox [0 0 612 792] /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Font << /F1 6 0 R >> >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
        b"6 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return buf.getvalue()


def build_docx_with_table_bytes() -> bytes:
    """Build a realistic DOCX resume mixing paragraphs and a 2-column table."""
    document = docx.Document()
    document.add_paragraph("Elena Rostova")
    document.add_paragraph("Staff Backend Engineer")
    document.add_paragraph(
        "elena.rostova@example.com | +1 (415) 555-0192 | San Francisco, CA | linkedin.com/in/elena-rostova | github.com/erostova"
    )
    document.add_paragraph("Summary")
    document.add_paragraph(
        "Distributed systems engineer focused on reliable Python APIs and PostgreSQL storage."
    )

    document.add_paragraph("Experience")
    table = document.add_table(rows=1, cols=2)
    row = table.rows[0]
    row.cells[0].text = "Principal Engineer | Orbit Data Inc"
    row.cells[1].text = "Mar 2021 - Present"
    document.add_paragraph("- Reduced p99 API latency by 42% using async FastAPI workers")

    document.add_paragraph("Education")
    document.add_paragraph("B.S. in Computer Science | UC Berkeley | 2017 | GPA: 3.9/4.0")

    document.add_paragraph("Skills")
    document.add_paragraph("Backend: Python, FastAPI, PostgreSQL, Docker, AWS")

    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


FULL_TXT_RESUME = """Alex Mercer
Senior Full-Stack Engineer
alex.mercer@example.com | (555) 234-5678 | Seattle, WA | linkedin.com/in/alexmercer | github.com/amercer | https://alexmercer.dev

Professional Summary
Product-minded engineer with 6 years building TypeScript and Python web applications.

Work Experience
Senior Software Engineer | Northstar Labs | Remote | Jan 2022 - Present
- Architected FastAPI microservices serving 2M daily requests with zero downtime
  across three AWS regions
- Led migration from REST to typed GraphQL endpoints, cutting payload size by 35%

Software Engineer at Brightwave Systems (2019 - 2021)
- Built React and Next.js analytics dashboards for enterprise logistics teams

Projects
Zume ATS Analyzer | FastAPI, React, Docker | 2024 | https://github.com/amercer/zume
- Implemented deterministic multi-format resume parser with zero LLM overhead

Education
University of Washington
Bachelor of Science in Computer Science | 2015 - 2019
GPA: 3.85/4.0
Relevant Coursework: Algorithms, Distributed Systems

Skills
Languages: Python, TypeScript, C++, C#, Node.js
Cloud & DevOps: AWS, Docker, CI/CD, PostgreSQL

Certifications
AWS Certified Developer - Associate | Amazon Web Services | 2023

Languages
English (Native), Spanish (Conversational)

Awards
Hackathon First Place - Northwest Cloud Summit 2023
"""


def test_parse_txt_full_resume():
    parser = ResumeParser()
    res = parser.parse_bytes(FULL_TXT_RESUME.encode("utf-8"), "alex_mercer.txt")
    p = res.profile

    assert res.source_format == "txt"
    assert res.warnings == []
    assert res.confidence_score == 100.0
    assert p.personal.name == "Alex Mercer"
    assert p.personal.headline == "Senior Full-Stack Engineer"
    assert p.personal.email == "alex.mercer@example.com"
    assert "(555) 234-5678" in p.personal.phone
    assert p.personal.location == "Seattle, WA"
    assert p.personal.linkedin == "linkedin.com/in/alexmercer"
    assert p.personal.github == "github.com/amercer"
    assert p.personal.website == "https://alexmercer.dev"
    assert "6 years building TypeScript and Python" in p.summary

    assert len(p.experience) == 2
    assert p.experience[0].position == "Senior Software Engineer"
    assert p.experience[0].company == "Northstar Labs"
    assert p.experience[0].location == "Remote"
    assert p.experience[0].duration == "Jan 2022 - Present"
    assert len(p.experience[0].bullets) == 2
    assert "across three AWS regions" in p.experience[0].bullets[0]
    assert p.experience[1].position == "Software Engineer"
    assert p.experience[1].company == "Brightwave Systems"
    assert p.experience[1].duration == "2019 - 2021"

    assert len(p.projects) == 1
    assert p.projects[0].name == "Zume ATS Analyzer"
    assert "FastAPI" in p.projects[0].technologies
    assert p.projects[0].url == "https://github.com/amercer/zume"

    assert len(p.education) == 1
    assert p.education[0].institution == "University of Washington"
    assert p.education[0].degree == "Bachelor of Science"
    assert p.education[0].field == "Computer Science"
    assert p.education[0].duration == "2015 - 2019"
    assert p.education[0].gpa == "3.85/4.0"
    assert any("Algorithms" in h for h in p.education[0].highlights)

    assert "C++" in p.skills
    assert "C#" in p.skills
    assert "Node.js" in p.skills
    assert "CI/CD" in p.skills
    assert "AWS" in p.skills

    assert len(p.certifications) == 1
    assert p.certifications[0].name == "AWS Certified Developer - Associate"
    assert p.certifications[0].issuer == "Amazon Web Services"
    assert p.certifications[0].date == "2023"

    assert p.languages == ["English (Native)", "Spanish (Conversational)"]
    assert len(p.custom_sections) == 1
    assert p.custom_sections[0].title == "Awards"
    assert "Hackathon First Place" in p.custom_sections[0].items[0]


def test_parse_pdf_fixture_and_api(client):
    pdf_lines = [
        "Maya Lin",
        "maya.lin@example.com | (555) 123-4567 | Austin, TX",
        "Experience",
        "Backend Engineer | CloudScale LLC | 2021 - Present",
        "- Built Python data pipelines processing 1M events/day",
        "Education",
        "M.S. in Data Science | UT Austin | 2021",
        "Skills",
        "Python, FastAPI, PostgreSQL, Docker",
    ]
    pdf_bytes = build_pdf_bytes(pdf_lines)

    response = client.post(
        "/api/parse-resume",
        files={"file": ("maya_lin.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["source_format"] == "pdf"
    assert data["profile"]["personal"]["name"] == "Maya Lin"
    assert data["profile"]["personal"]["email"] == "maya.lin@example.com"
    assert len(data["profile"]["experience"]) == 1
    assert data["profile"]["experience"][0]["company"] == "CloudScale LLC"
    assert len(data["profile"]["education"]) == 1
    assert "FastAPI" in data["profile"]["skills"]
    assert "Maya Lin" in data["raw_text"]


def test_parse_docx_with_table_and_api(client):
    docx_bytes = build_docx_with_table_bytes()
    response = client.post(
        "/api/parse-resume",
        files={
            "file": (
                "elena_rostova.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    data = response.json()
    p = data["profile"]
    assert data["source_format"] == "docx"
    assert p["personal"]["name"] == "Elena Rostova"
    assert p["personal"]["headline"] == "Staff Backend Engineer"
    assert p["personal"]["email"] == "elena.rostova@example.com"
    assert len(p["experience"]) == 1
    assert p["experience"][0]["position"] == "Principal Engineer"
    assert p["experience"][0]["company"] == "Orbit Data Inc"
    assert p["experience"][0]["duration"] == "Mar 2021 - Present"
    assert "Reduced p99 API latency" in p["experience"][0]["bullets"][0]
    assert p["education"][0]["gpa"] == "3.9/4.0"
    assert "PostgreSQL" in p["skills"]


def test_strict_no_fabrication_on_sparse_resume(client):
    sparse = "Jane Smith\njane@example.com\n\nSkills\nPython\n"
    response = client.post(
        "/api/parse-resume",
        files={"file": ("sparse.txt", sparse.encode("utf-8"), "text/plain")},
    )
    assert response.status_code == 200
    p = response.json()["profile"]
    assert p["personal"]["name"] == "Jane Smith"
    assert p["personal"]["email"] == "jane@example.com"
    assert p["personal"]["phone"] == ""
    assert p["personal"]["headline"] == ""
    assert p["personal"]["location"] == ""
    assert p["personal"]["linkedin"] == ""
    assert p["personal"]["github"] == ""
    assert p["personal"]["website"] == ""
    assert p["summary"] == ""
    assert p["experience"] == []
    assert p["education"] == []
    assert p["projects"] == []
    assert p["certifications"] == []
    assert p["languages"] == []
    assert p["skills"] == ["Python"]


def test_bullet_keywords_do_not_break_section_boundaries():
    text = """Jordan Blake
jordan@example.com

Experience
Product Engineer | Foundry Co | 2022 - Present
- Built skills matrix and improved user experience across onboarding
- Partnered with education teams on internal tooling

Skills
TypeScript, React
"""
    parser = ResumeParser()
    res = parser.parse_text(text)
    assert len(res.profile.experience) == 1
    assert len(res.profile.experience[0].bullets) == 2
    assert "skills matrix" in res.profile.experience[0].bullets[0]
    assert res.profile.education == []
    assert res.profile.skills == ["TypeScript", "React"]


def test_scanned_empty_pdf_returns_warning_not_crash(client):
    empty_pdf = build_pdf_bytes([])
    response = client.post(
        "/api/parse-resume",
        files={"file": ("scanned.pdf", empty_pdf, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["source_format"] == "pdf"
    assert data["raw_text"] == ""
    assert data["confidence_score"] == 0.0
    assert any("scanned image" in w.lower() for w in data["warnings"])


def test_invalid_extension_and_empty_file_rejected(client):
    bad_ext = client.post(
        "/api/parse-resume",
        files={"file": ("avatar.png", b"\x89PNG\r\n", "image/png")},
    )
    assert bad_ext.status_code == 400

    empty_file = client.post(
        "/api/parse-resume",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_file.status_code == 400


def test_legacy_extract_resume_still_works(client):
    pdf_bytes = build_pdf_bytes(
        [
            "Sam Rivera",
            "sam@example.com",
            "Skills",
            "Python, Docker",
        ]
    )
    response = client.post(
        "/extract_resume",
        files={"file": ("sam.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["extracted_info"]["name"] == "Sam Rivera"
    assert data["extracted_info"]["contact_info"]["email"] == "sam@example.com"
    assert "Python" in data["extracted_info"]["skills"]
