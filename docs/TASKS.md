# Zume — Living Task Tracker

Last updated: 2026-11-29

## Phase 0 — Context Map, Task Tracker & Environment Setup
- [x] Audit repository and lock architectural decisions with user
- [x] Create `docs/CONTEXT_MAP.md` and `docs/TASKS.md`
- [x] Update `backend/app/requirements.txt` & `dev-requirements.txt` for Python 3.14 + `google-genai`
- [x] Recreate `backend/.venv` on Python 3.14.7 and install backend dependencies
- [x] Uncomment `GEMINI_API_KEY` in `backend/.env` (without exposing key value)
- [x] Fix `backend/app/main.py` missing imports (`WorkExperience`, `Education`) and add `/health`
- [x] Update & pass baseline `backend/app/tests/test_main.py` via `pytest` (6/6 passed)
- [x] Run lightweight Gemini Free Tier key verification (`models.list()` reached Google API and returned `400 INVALID_ARGUMENT / API_KEY_INVALID` — valid Gemini API key needed from user before Phase 2)
- [x] Install `frontend` dependencies (`npm install --no-audit --no-fund`: 644 packages installed) and record baseline `npm run build` status
- [x] **Gate**: Report Phase 0 results and ask user before starting Phase 1

## Phase 1 — Upgraded Local Multi-Format Resume Parser & Profile Schema
- [x] Define `CandidateProfile` & structured schemas in `backend/app/models.py` (personal, summary, experience, education, projects, skills, certifications, languages, custom_sections, raw fallback)
- [x] Upgrade `backend/app/resume_parser.py` to support PDF (`pdfplumber`), DOCX (`python-docx` paragraphs + tables), and TXT locally (`0` Gemini calls) with strict non-fabrication guarantees
- [x] Clean up legacy parser duplicates (`resume_parser_old.py`, `resume_parser_no_spacy.py`)
- [x] Add `POST /api/parse-resume` & `POST /api/validate-resume` returning structured profile + confidence + raw fallback text + warnings
- [x] **Test**: Unit & integration tests (`backend/app/tests/test_parser.py`) using PDF, DOCX, and TXT fixtures + empty/scanned/sparse edge cases
- [x] **Gate**: Report Phase 1 test results and ask user before starting Phase 2

## Phase 2 — Local JD Analyzer, Live Match/Gap Engine & Single-Call Gemini Tailor
- [x] Build local JD Analyzer (`POST /api/analyze-jd`) with section detection, skill/alias taxonomy, and requirement phrase extraction (`0` Gemini calls)
- [x] Build local Match & Gap Engine (`POST /api/match-profile-jd`) computing matched skills, missing gaps, experience/education checks, and ATS checks (`0` Gemini calls)
- [x] Build single-call Gemini Tailoring endpoint (`POST /api/tailor-resume`) with:
  - Strict prompt + restricted schema forbidding fabricated companies, dates, degrees, skills, or metrics
  - Input-hash LRU cache to preserve Gemini free-tier quota
  - Rate-limit/retry handling + 30s HTTP timeout (`gemini-3.5-flash-lite` default)
  - Local Anti-Hallucination Verifier checking tailored output against original `CandidateProfile`
- [x] **Test**: Unit tests (`test_phase2.py`) for local JD/gap engine, cache hit behavior, anti-hallucination verifier, and live `gemini-3.5-flash-lite` grounding test
- [x] **Gate**: Report Phase 2 test results and ask user before starting Phase 3

## Phase 3 — Editorial Split-Studio UI/UX & Full Integration
- [x] Design & implement cohesive **Editorial Split-Studio** aesthetic (paper-and-ink palette, `Newsreader`/`Plus Jakarta Sans`/`JetBrains Mono`, 3-step studio: `Profile -> Role & Gaps -> Tailored`)
- [x] Remove fake `localStorage` auth gate, mock PDF downloader, and broken placeholder assets/links
- [x] Fix prop-to-state sync bugs via strictly controlled structured editors (`profile-step.tsx`)
- [x] Replace mock `ResumeUpload` and `ResumeRating` with real FastAPI integration + live local Gap panel
- [x] Add transparent Tailored Review mode (grounding verification banner, change rationale, inline copy refinement, Original/Tailored preview toggle)
- [x] **Test**: TypeScript, ESLint (`npm run lint`), `npm run build`, backend `pytest`, and live HTTP smoke test
- [x] **Gate**: Report Phase 3 results and ask user before starting Phase 4

## Phase 4 — Print-Grade Vector PDF Export & Final Polish
- [x] Fix `@media print` grid/sticky pagination bugs (`.print-studio-main`, `.print-sticky-reset`, `.resume-section-heading`) in `globals.css`
- [x] Add `Std`/`Compact` density toggle, clickable PDF links (`mailto:`/`https://`), and smart export filename (`<Name>_Resume[_Tailored]`)
- [x] **Test**: `npm run lint && npm run build`, `pytest` (19/19 offline), and live headless browser verification of full local studio flow (`0` console errors, `0` failed requests, `0` Gemini calls used)
- [x] **Gate**: Report Phase 4 results and ask user before starting Phase 5

## Phase 5 — Local Docker Compose (PostgreSQL + Redis) & Real-World PDF Parser Overhaul
- [x] Overhaul `resume_parser.py` for real-world Google Docs/Word PDFs (`●` bullets, `—` em-dash dates, `Location:`/`Portfolio:` header labels, `.com.np` TLDs, parenthesized skills, project subtitles & `Github URL:` bullets, bulleted education, wrapped cert lines) + add `test_parse_real_world_two_page_resume`
- [x] Add `docker-compose.yml` running local `postgres:16-alpine` (`5432`) + `redis:7-alpine` (`6379`) with persistent volumes & healthchecks
- [x] Persist Gemini tailoring cache in Redis across backend restarts (`storage.py` `RedisTailorCache` + `gemini_tailor.py`)
- [x] Persist saved Candidate Profiles & Tailored Job Applications history in PostgreSQL (`storage.py` `PostgresStore` + `/api/profiles*` + `/api/applications*` + frontend `HistoryDrawer` & `Save to History`)
- [x] **Test**: Verified live `docker compose up -d` healthy containers, Redis restart-proof caching, Postgres CRUD, real 2-page PDF parsing, and frontend `npm run lint && npm run build`

## Phase 6 — Gemini Parse Verification & Full-Stack Docker Compose
- [x] Implement `GeminiParseVerifier` (`backend/app/gemini_parse_verifier.py`) with `POST /api/parse-resume?verify_with_gemini=true`, `POST /api/verify-parse`, Redis cache (`zume:parse_verify:`), and ungrounded-contact revert guardrail
- [x] Add frontend parse verification toggle, badge (`Verified accurate` / `Auto-corrected`), and `Re-verify` button in `profile-step.tsx`
- [x] Add `backend/Dockerfile`, `frontend/Dockerfile` (`output: "standalone"`), `.dockerignore` files, and update `docker-compose.yml` to run all 4 services (`postgres`, `redis`, `backend`, `frontend`)
- [x] **Test**: All 26 offline tests + live Gemini parse-verification test (`test_live_gemini_parse_verification`), `npm run lint && npm run build`, and live 4-container `docker compose up -d --build` verified (`/health` + `http://localhost:3000/`)
- [x] Add Certificate `url` support (backend schema + parser + frontend input + clickable PDF link), fix `"Analyze Locally"` feedback/scroll UX, add `README.md` + `.env.example` templates, and clean `.gitignore`

## Phase 7 — Resume Rating & Zero-Config Company Email Composer
- [x] Extract & prioritize company hiring emails (`contact_emails`) and `company_name` in `jd_analyzer.py` (`0` AI calls)
- [x] Implement deterministic 100-pt Resume Rating rubric + optional Redis-cached Gemini Recruiter Critique (`resume_rater.py`, `POST /api/rate-resume`)
- [x] Add `ResumeRatingDialog` (`Rate` button) and `EmailComposerDialog` (`Email` button with Gmail Web, `mailto:`, Copy, and `Export PDF First`)
- [x] **Test**: Added `test_rating_and_email.py`, verified full `pytest` suite, `npm run lint && npm run build`, and Docker Compose stack rebuild

---

## Phase Test & Verification Log
- **Phase 7 — Resume Rating & Zero-Config Company Email Composer (2026-11-29)**:
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **30 passed, 2 skipped in 1.88s** (includes `test_rating_and_email.py` for hiring email prioritization, local 100-pt rubric, Redis-cached Gemini critique, and `/api/rate-resume`).
  - `cd frontend && npm run lint && npm run build` → **exit 0** (`✔ No ESLint warnings or errors`, `✓ Compiled successfully in 3.0s`).
  - Rebuilt & verified all 4 Docker Compose containers (`zume-postgres`, `zume-redis`, `zume-backend`, `zume-frontend`).
- **Phase 6 — Gemini Parse Verification & Full-Stack Docker Compose (2026-11-29)**:
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **26 passed, 2 skipped in 1.65s** (includes `test_parse_verifier.py` unit, Redis cache, and `/api/parse-resume?verify_with_gemini=true` tests).
  - `RUN_LIVE_GEMINI_TESTS=1 PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests/test_parse_verifier.py -k test_live_gemini_parse_verification -v` → **1 passed in 10.97s**.
  - `cd frontend && npm run lint && npm run build` → **exit 0** (`standalone` build, `✔ No ESLint warnings or errors`).
  - `docker compose up -d --build` → all 4 containers (`zume-postgres`, `zume-redis`, `zume-backend`, `zume-frontend`) up; `GET http://localhost:8000/health` and `GET http://localhost:3000/` verified live.
- **Phase 5 + Real-World Parser Overhaul (2026-11-29)**:
  - `docker compose up -d` → `zume-postgres` (`postgres:16-alpine`) and `zume-redis` (`redis:7-alpine`) both `Up (healthy)`.
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **22 passed, 1 skipped in 1.55s** (includes `test_parse_real_world_two_page_resume` + `test_redis_restart_proof_cache` + `test_postgres_profiles_and_applications_crud`).
  - `cd frontend && npm run lint && npm run build` → **exit 0** (`✔ No ESLint warnings or errors`, `✓ Compiled successfully in 3.0s`).
- **Phase 4 (2026-11-29)**:
  - `cd frontend && npm run lint && npm run build` → **exit 0** (`✔ No ESLint warnings or errors`, `✓ Compiled successfully in 2000ms`).
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **19 passed, 1 skipped in 1.97s**.
  - Live Browser UI Verification (`http://127.0.0.1:3000/` + FastAPI `http://127.0.0.1:8000`): 0 console errors, 0 failed network requests, `API + Gemini Ready` badge active, Sample profile rendered across `editorial`/`executive`/`minimal` and `Std`/`Compact` modes without clipping/overflow, and Step 02 local Match & Gap Dossier rendered `79% Baseline Match` with verified matches, honest gaps (`Go`, `Kubernetes`, `CI/CD`), and 5 ATS checks using 0 Gemini calls.
- **Phase 3 (2026-11-29)**:
  - `cd frontend && npm run lint && npm run build` → **exit 0** (`✔ No ESLint warnings or errors`, `✓ Compiled successfully in 17.0s`, `✓ Linting and checking validity of types`, static routes `/` and `/resume-builder` built).
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **19 passed, 1 skipped in 0.90s**.
  - Live HTTP smoke test (`uvicorn` `:8000` + `next start` `:3000`): `GET /health` → `{"status":"ok","gemini_configured":true}`, `GET /` → `200 OK`, `GET /resume-builder` → `307 Temporary Redirect` to `/`.
- **Phase 2 (2026-11-29)**:
  - Verified updated `GEMINI_API_KEY` (`21` Gemini models accessible; `gemini-3.5-flash-lite` responded in 1.46s and selected as default with 30s timeout).
  - `RUN_LIVE_GEMINI_TESTS=1 PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests/test_phase2.py -k test_live_gemini_tailoring_grounded -v` → **1 passed in 2.23s** (confirmed grounded tailoring kept `Kubernetes` and `Rust` out of tailored skills and listed in `missing_required_skills`).
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **19 passed, 1 skipped in 1.13s** (all Phase 0, 1, and offline Phase 2 tests green).
- **Phase 1 (2026-11-29)**:
  - Removed legacy `resume_parser_old.py` and `resume_parser_no_spacy.py`; removed NLTK/TextBlob dependency from `requirements.txt`.
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **14 passed in 0.56s** (6 in `test_main.py`, 8 in `test_parser.py` covering full TXT resume, real PDF upload, DOCX with table layout, strict no-fabrication on sparse resume, bullet keyword boundary safety, scanned-empty PDF warning, invalid/empty file rejection, and legacy `/extract_resume`).
- **Phase 0 (2026-11-29)**:
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests/test_main.py -v` → **6 passed in 8.59s** (`test_home_route`, `test_about_route`, `test_health_route`, `test_validate_resume_rejects_non_pdf`, `test_validate_resume_accepts_pdf`, `test_analyze_job_description`).
  - Gemini key check (`google.genai.Client(api_key=...).models.list()`) → Reached `generativelanguage.googleapis.com` and returned `400 INVALID_ARGUMENT` (`API_KEY_INVALID`). User needs to replace `GEMINI_API_KEY` in `backend/.env` with a valid Gemini Free Tier key before Phase 2.
  - `cd frontend && npm install --no-audit --no-fund` → **exit 0** (644 packages installed).
  - `cd frontend && npm run build` → Next.js 15.3.1 compiled in 9.0s, then failed on pre-existing ESLint `@typescript-eslint/no-unused-vars` errors in mock/auth files (`app/actions/generate-pdf.ts`, `components/auth-provider.tsx`, `components/resume-builder/resume-rating.tsx`), which are scheduled to be replaced/removed in Phases 3 & 4.
