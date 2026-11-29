# Zume — Visual Context Map

Last updated: 2026-11-29 (Full-Stack Docker Compose + Gemini Parse Verification)

## 1. Project Vision & Locked Decisions

- **Product**: Zume — a local-first, job-description-tailored resume builder.
- **Non-Negotiable Grounding Rule**: **Never fabricate information.** Missing fields remain empty, and missing JD requirements are surfaced honestly as **Gaps**. Tailoring may only reorder, prioritize, and refine the wording of verified candidate facts.
- **Gemini Free-Tier Budget Rule**: **Local-first, 1 single Gemini call per tailor action.**
  - Resume parsing (PDF / DOCX / TXT): 100% local (`0` Gemini calls)
  - Profile editing / manual entry: 100% local (`0` Gemini calls)
  - JD keyword/requirement analysis & Live Match/Gap scoring: 100% local (`0` Gemini calls)
  - Role-specific wording tailoring, summary alignment & prioritization: **1 Gemini call** (input-hash cached + local anti-hallucination verifier)
  - Vector PDF export: 100% local (`0` Gemini calls)
- **UI/UX Direction (Locked)**: **Editorial Split-Studio** — direct entry into a tactile 3-step studio (`Profile -> JD & Gaps -> Tailored Resume & PDF`) with a refined paper-and-ink aesthetic and zero generic SaaS fluff.
- **Auth Handling (Locked)**: Remove fake `localStorage` auth gate for now so users can upload, tailor, and export directly.
- **PDF Export (Locked)**: Browser print-grade vector PDF (`@media print` stylesheet) — exact visual match to preview with ATS-selectable text.

---

## 2. Target Architecture & Data Flow

```mermaid
flowchart TD
    subgraph LOCAL1["100% Local — 0 Gemini Calls (Instant & Unlimited)"]
        UP["Upload PDF / DOCX / TXT\nor Manual Entry"] --> PARSE["Upgraded Local Parser\npdfplumber + python-docx + section/entry heuristics\n+ raw text fallback"]
        PARSE --> PROF["Verified Candidate Profile\n(User reviews & edits)"]
        JD["Target Job Description"] --> JDA["Local JD Analyzer\nSection split + skill/alias matcher\n+ phrase/requirement extraction"]
        PROF & JDA --> GAP["Local Match & Gap Engine\n• Matched vs. Missing skills (live)\n• Experience/Education/ATS checks"]
    end

    subgraph AI["Gemini Free Tier — 1 Single Call per Tailor Action"]
        TAILOR["POST /api/tailor-resume\nReceives: Verified Profile + JD + Local Gaps\n• Tailors summary using existing facts\n• Reorders & sharpens bullets to match JD\n• Prioritizes existing skills\n• Returns per-change rationale"]
    end

    subgraph LOCAL2["100% Local Guardrail & Export — 0 Gemini Calls"]
        VERIFY["Local Anti-Hallucination Verifier\nChecks companies, dates, degrees & skill tokens\nagainst original profile + hash cache"]
        EXPORT["Studio Review + @media print Vector PDF Export"]
    end

    PROF & JDA & GAP -->|"User clicks Tailor with Gemini"| TAILOR
    TAILOR --> VERIFY --> EXPORT
```

---

## 3. Codebase File Reference Map

### Backend (`backend/`)
| File | Current Role & Status | Upcoming Phase Action |
|---|---|---|
| `README.md`, `backend/.env.example`, `frontend/.env.example` | Public setup guide (Docker Compose + local dev + API docs) and safe environment templates. | Complete. |
| `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Full-stack local Docker Compose (`postgres:16-alpine`, `redis:7-alpine`, `backend` on `:8000`, standalone `frontend` on `:3000`) with healthchecks and volumes. | Complete. |
| `backend/app/main.py` | FastAPI app (`/health` reporting Gemini/Postgres/Redis, `/api/parse-resume?verify_with_gemini=...`, `/api/verify-parse`, `/api/analyze-jd`, `/api/match-profile-jd`, `/api/tailor-resume`, `/api/profiles*`, `/api/applications*`). | Complete. |
| `backend/app/models.py` | Pydantic models including `CandidateProfile`, `ParseResumeResponse`, `ParseVerificationMeta`, `VerifyParseRequest`, `VerifyParseResponse`, `JDAnalysisResponse`, `MatchGapReport`, `TailorResumeResponse`, `SavedProfileRecord`, `SavedApplicationRecord`. | Complete. |
| `backend/app/gemini_parse_verifier.py` | `GeminiParseVerifier` (`gemini-3.5-flash-lite`, `temperature=0.0`, Redis cache `zume:parse_verify:`) auditing local parser output against `raw_text`, auto-correcting defects, and reverting ungrounded contact fields. | Complete. |
| `backend/app/storage.py` | `RedisTailorCache` (persistent Redis + in-memory fallback) and `PostgresStore` (auto-migrating `saved_profiles` & `tailored_applications` JSONB tables). | Complete (Phase 5). |
| `backend/app/resume_parser.py` | Local multi-format parser (`PDF`, `DOCX` paragraphs+tables, `TXT`) supporting Unicode bullets (`●`), em-dash dates, `Location:`/`Portfolio:` labels, parenthesized skills, project URLs/subtitles, and bulleted education. | Complete (Phase 1 + Overhaul). |
| `backend/app/jd_analyzer.py` | Local JD analyzer (`0` Gemini calls) with 100+ skill/alias taxonomy, section splitting, years/degree extraction, company label & hiring email extraction (`contact_emails`). | Complete. |
| `backend/app/resume_rater.py` | Deterministic 100-pt Resume Rating engine (`0` Gemini calls) + optional cached Gemini recruiter critique (`RedisRatingCache`, `zume:rating_ai:`). | Complete. |
| `backend/app/match_engine.py` | Local Match & Gap Engine (`0` Gemini calls) computing matched evidence locations, missing skill gaps, merged experience years, education alignment, and ATS checks. | Complete (Phase 2). |
| `backend/app/gemini_tailor.py` | Single-call Gemini tailoring service (`gemini-3.5-flash-lite` default, 30s timeout, SHA-256 Redis-backed cache) + local anti-hallucination verifier. | Complete (Phase 2 + Phase 5). |
| `backend/app/requirements.txt` | Python 3.14 dependencies (`fastapi`, `pdfplumber`, `python-docx`, `phonenumbers`, `google-genai`, `redis`, `psycopg[binary]`). | — |
| `backend/app/dev-requirements.txt` | Includes `-r requirements.txt` and `pytest>=8.0.0`. | — |
| `backend/app/tests/test_main.py`, `test_parser.py`, `test_phase2.py`, `test_storage.py` | 22 passing tests (routes, 9 parser cases incl. real 2-page DevOps/Full-Stack PDF, JD/gap/verifier, live Redis & Postgres CRUD) + 1 live `gemini-3.5-flash-lite` test (`RUN_LIVE_GEMINI_TESTS=1`). | Complete. |
| `backend/.env` | Contains verified working `GEMINI_API_KEY` (`gemini-3.5-flash-lite` tested live). Never commit or print values. | — |
| `backend/app/nltk_data/` | Local NLTK corpora (`corpora/`). | Verify/load offline in Phase 1 if needed. |

### Frontend (`frontend/`)
| File | Current Role & Status | Upcoming Phase Action |
|---|---|---|
| `frontend/app/layout.tsx` | Root layout with `Newsreader`, `Plus_Jakarta_Sans`, `JetBrains_Mono`, archival stone background, and `Toaster`. | Complete (Phase 3). |
| `frontend/app/page.tsx` | Direct entry into `<StudioWorkspace />` (3-step Editorial Split-Studio). | Complete (Phase 3). |
| `frontend/app/resume-builder/page.tsx` | Redirects cleanly (`307`) to `/`. | Complete (Phase 3). |
| `frontend/app/globals.css` | Editorial Atelier theme variables + `@media print` rules (`.print-studio-main`, `.print-sticky-reset`, `.resume-section-heading`, `.resume-entry`, clean link printing). | Complete (Phase 4). |
| `frontend/lib/types.ts`, `frontend/lib/samples.ts` | Canonical TS interfaces matching `backend/app/models.py` + `EMPTY_PROFILE` & opt-in `SAMPLE_PROFILE`/`SAMPLE_JD`. | Complete (Phase 3). |
| `frontend/lib/api.ts` | Typed FastAPI client (`checkHealth`, `parseResumeFile`, `analyzeJD`, `matchProfileToJD`, `tailorResume`). | Complete (Phase 3). |
| `frontend/components/studio/studio-workspace.tsx` | Main Split-Studio shell with `localStorage` (`zume-studio-v2`) persistence, live API/DB/Redis health badge, History library trigger, template switcher, `Std`/`Compact` density toggle, `Original`/`Tailored` preview toggle, and smart-filename `window.print()` PDF export. | Complete (Phase 5). |
| `frontend/components/studio/history-drawer.tsx` | Editorial Saved Library dialog backed by PostgreSQL (`/api/profiles`, `/api/applications`) for saving/loading base profiles and tailored job applications. | Complete (Phase 5). |
| `frontend/components/studio/resume-rating-dialog.tsx` | Resume Quality Scorecard dialog (`POST /api/rate-resume` local rubric + opt-in cached Gemini recruiter critique). | Complete. |
| `frontend/components/studio/email-composer-dialog.tsx` | Zero-config application email composer pre-filled with JD-extracted hiring emails and verified profile facts (`Gmail Web`, `mailto:`, `Copy`, `Export PDF First`). | Complete. |
| `frontend/next.config.ts` | Configures `output: "standalone"` for slim Docker production images. | Complete. |
| `frontend/components/studio/profile-step.tsx` | Step `01` — local `.pdf`/`.docx`/`.txt` uploader with optional Gemini verification & auto-correction toggle + status badge + raw-text inspector + controlled editors. | Complete. |
| `frontend/components/studio/jd-gap-step.tsx` | Step `02` — live debounced local Match & Gap Dossier (`0` AI calls), honest missing-skill gaps with opt-in `+ I have this`, ATS checks, and single-call Gemini trigger. | Complete (Phase 3). |
| `frontend/components/studio/tailor-review-step.tsx` | Step `03` — grounding verification banner, Before/After score delta, `Save to History` button, transparent change rationale cards, inline copy refinement, and adopt-into-profile button. | Complete (Phase 5). |
| `frontend/components/studio/resume-sheet.tsx` | Pure structured US-Letter paper renderer supporting `editorial`, `executive`, and `minimal` ATS-clean templates, `standard`/`compact` density, and clickable PDF hyperlinks. | Complete (Phase 4). |

---

## 4. Environment & Run Commands

- **Backend Python venv**: `backend/.venv` (Python 3.14.7)
- **Run Backend API**:
  ```bash
  cd backend/app && ../venv_or_.venv: ../ .venv/bin/uvicorn main:app --reload --port 8000
  # Specifically from repo root:
  PYTHONPATH=backend/app backend/.venv/bin/uvicorn main:app --reload --port 8000
  ```
- **Run Backend Tests**:
  ```bash
  PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v
  ```
- **Run Frontend**:
  ```bash
  cd frontend && npm run dev
  ```
- **Build Frontend**:
  ```bash
  cd frontend && npm run build
  ```
