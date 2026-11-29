# Zume — Grounded Resume Tailoring Studio

Zume parses your existing resume locally, analyzes target job descriptions with **zero wasted AI calls**, highlights honest skill gaps without fabricating qualifications, and uses a **single cached Gemini Free Tier call** to tailor your wording to the role—exporting an ATS-clean vector PDF.

---

## Core Principles

- **Zero Fabricated Facts**: Missing fields remain empty (`""` / `[]`), and missing job-description requirements are flagged honestly as **Gaps**. A local anti-hallucination verifier locks immutable fields (`company`, `position`, `dates`, `education`, `certifications`) and strips or flags any ungrounded additions.
- **Local-First for Gemini Free Tier**:
  - Multi-format parsing (**PDF**, **DOCX** paragraphs + tables, **TXT**): **0 Gemini calls** (optional cached Gemini audit & auto-correction toggle available).
  - Job-description keyword/alias extraction, live match scoring, gap detection, and ATS checks: **0 Gemini calls**.
  - Tailored wording & summary alignment: **1 Gemini call** (persisted in **Redis** so repeat requests cost 0 calls).
  - Vector PDF export: **0 Gemini calls** (browser print-grade `@media print` sheet with selectable text and clickable links).

---

## Architecture

```mermaid
flowchart TD
    UP["Upload PDF / DOCX / TXT or Manual Entry"] --> PARSE["Local Multi-Format Parser\n(pdfplumber + python-docx)"]
    PARSE -->|"Optional (1 cached call)"| AUDIT["Gemini Parse Verifier\nAudits & auto-corrects against raw text"]
    AUDIT --> PROF["Verified Candidate Profile"]
    JD["Target Job Description"] --> JDA["Local JD & Gap Engine\n(0 Gemini calls)"]
    PROF & JDA --> GAP["Live Match %, Evidence & Honest Gaps"]
    PROF & JDA & GAP -->|"1 cached call"| TAILOR["Gemini Tailor + Anti-Hallucination Verifier"]
    TAILOR --> REDIS[("Redis 7\nPersistent Cache")]
    TAILOR --> PG[("PostgreSQL 16\nProfiles & Application History")]
    TAILOR --> PDF["Editorial Studio Preview & Vector PDF"]
```

---

## Quick Start (Docker Compose — Recommended)

Runs the full stack (`postgres`, `redis`, `backend`, `frontend`) with one command.

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) / Docker Engine with Docker Compose v2
- A free **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 1. Clone and configure environment
```bash
git clone https://github.com/AnimeshA867/zume.git
cd zume
cp backend/.env.example backend/.env
```
Open `backend/.env` and set your key:
```env
GEMINI_API_KEY=your_actual_gemini_api_key
```

### 2. Build and start all 4 services
```bash
docker compose up -d --build
```
Check container health:
```bash
docker compose ps
```
You should see `zume-postgres`, `zume-redis`, `zume-backend` (`http://localhost:8000`), and `zume-frontend` (`http://localhost:3000`) running.

### 3. Open Zume
Visit **http://localhost:3000** in your browser. The header badge will show **`API · DB · Redis Ready`**.

To stop the stack later:
```bash
docker compose down
```

---

## How to Use Zume

1. **Step 01 — Profile**:
   - Upload an existing `.pdf`, `.docx`, or `.txt` resume (with optional Gemini extraction verification & auto-correction enabled by default), or enter your information manually, or click **Sample** in the header to explore.
   - Add clickable **Credential Links** to certifications, project URLs, GitHub, LinkedIn, and portfolio links.
2. **Step 02 — Role & Gaps**:
   - Paste any target job description. Local analysis updates automatically (or click **Analyze Locally** to jump straight to the dossier).
   - Review **Verified Matches**, **Honest Gaps** (only click `+ I have this` if you genuinely possess the skill), and **ATS Readiness Checks**.
   - Click **Tailor with Gemini (1 Call)**.
3. **Step 03 — Tailored Review, Rating & Email**:
   - Inspect the **Grounding Verification** banner, `Before → After` match score, and line-by-line rationale cards.
   - Click **Rate** to view a deterministic 100-point rubric score (`Impact`, `Clarity`, `Structure`, `Skill Evidence`, `Role Alignment`) plus an optional cached Gemini recruiter critique.
   - Click **Email** (or **Draft Application Email** when a company email is detected in the JD) to draft a grounded email pre-addressed to the company and open it directly in **Gmail** or your **Mail App** with zero SMTP setup.
   - Refine copy inline, click **Save to History** to archive into PostgreSQL (accessible anytime via **History** in the header), choose a template (`Editorial` / `Executive` / `Minimal`) and density (`Std` / `Compact`), and click **Export PDF**.
   - **PDF Print Tip**: In the browser print dialog, choose **Save as PDF** and uncheck **Headers and footers** for a clean ATS-selectable document with clickable links.

---

## Local Development (Without Docker)

### 1. Start Postgres & Redis (or run backend without DB history)
```bash
docker compose up -d postgres redis
```

### 2. Backend (Python 3.12+ / FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r app/dev-requirements.txt
cp .env.example .env   # add your GEMINI_API_KEY
cd app
uvicorn main:app --reload --port 8000
```

### 3. Frontend (Next.js 15)
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Open **http://localhost:3000**.

---

## Testing

### Backend (`pytest`)
```bash
# Offline suite (routes, PDF/DOCX/TXT parser, JD/gap engine, verifier guardrails, mocked parse-audit)
PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v

# Optional live Gemini Free Tier smoke tests (consumes 2 API calls)
RUN_LIVE_GEMINI_TESTS=1 PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v
```
*(Note: `test_storage.py` automatically verifies live PostgreSQL and Redis when those containers are running and skips gracefully if stopped.)*

### Frontend (Lint & Production Build)
```bash
cd frontend
npm run lint
npm run build
```

---

## Key API Endpoints (`http://localhost:8000`)

| Endpoint | AI Calls | Description |
|---|---|---|
| `GET /health` | 0 | Reports API, Gemini key, PostgreSQL, and Redis status |
| `POST /api/parse-resume?verify_with_gemini=true` | 0–1 (cached) | Parses PDF/DOCX/TXT locally + optional Gemini audit/auto-correction |
| `POST /api/verify-parse` | 1 (cached) | Re-audits structured profile against `raw_text` |
| `POST /api/analyze-jd` | 0 | Extracts role title, company name, hiring emails, required/preferred skills, years, degree |
| `POST /api/match-profile-jd` | 0 | Live skill evidence matching, honest gaps & ATS checks |
| `POST /api/rate-resume` | 0–1 (cached) | Deterministic 100-pt resume rubric + optional cached Gemini recruiter critique |
| `POST /api/tailor-resume` | 1 (cached) | Single-call grounded tailoring + local anti-hallucination check |
| `GET/POST/DELETE /api/profiles` | 0 | Save & load base candidate profiles in PostgreSQL |
| `GET/POST/DELETE /api/applications` | 0 | Archive & reload tailored job applications in PostgreSQL |

---

## Troubleshooting

- **`API Offline` badge in header**: Ensure `docker compose ps` shows `zume-backend` healthy on port `8000` (or `uvicorn` is running locally).
- **Gemini `429` / quota message**: Free-tier Gemini limits requests per minute; Zume caches identical parse-audits and tailoring payloads in Redis automatically, so wait a few seconds before re-running with `force_refresh`.
- **Docker build disk space**: If Docker reports `no space left on device`, run `docker builder prune -f` before `docker compose up -d --build`.
