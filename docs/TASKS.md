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
- [ ] Build local JD Analyzer (`POST /api/analyze-jd`) with section detection, skill/alias taxonomy, and requirement phrase extraction (`0` Gemini calls)
- [ ] Build local Match & Gap Engine (`POST /api/match-profile-jd`) computing matched skills, missing gaps, experience/education checks (`0` Gemini calls)
- [ ] Build single-call Gemini Tailoring endpoint (`POST /api/tailor-resume`) with:
  - Strict prompt forbidding fabricated companies, dates, degrees, skills, or metrics
  - Input-hash cache to preserve Gemini free-tier quota
  - Rate-limit/retry handling
  - Local Anti-Hallucination Verifier checking tailored output against original `CandidateProfile`
- [ ] **Test**: Unit tests for local JD/gap engine, cache hit behavior, anti-hallucination verifier, and live Gemini tailoring test
- [ ] **Gate**: Report Phase 2 test results and ask user before starting Phase 3

## Phase 3 — Editorial Split-Studio UI/UX & Full Integration
- [ ] Design & implement cohesive **Editorial Split-Studio** aesthetic (paper-and-ink palette, refined typography, 3-step studio: `Profile -> JD & Gaps -> Tailored Resume & PDF`)
- [ ] Remove fake `localStorage` auth gate and broken placeholder assets/links
- [ ] Fix `PersonalDetails` and `ResumeSection` prop-to-state sync bugs
- [ ] Replace mock `ResumeUpload` and `ResumeRating` with real backend integration + live local Gap panel
- [ ] Add transparent Tailored Review mode (diff/change rationale + honest Gap prompts + editable sections)
- [ ] **Test**: TypeScript, ESLint, `npm run build`, and end-to-end flow verification
- [ ] **Gate**: Report Phase 3 results and ask user before starting Phase 4

## Phase 4 — Print-Grade Vector PDF Export & Final Polish
- [ ] Replace mock PDF downloader (`generate-pdf.ts` / `/api/download/[filename]`) with `@media print` vector PDF export & print-clean resume templates
- [ ] Remove/fix pre-existing Next 15 build blockers cleanly
- [ ] **Test**: Generate vector PDF from tailored resume, verify selectable text extraction via `pdfplumber`, and run full backend + frontend regression checks
- [ ] **Gate**: Final sign-off summary

---

## Phase Test & Verification Log
- **Phase 1 (2026-11-29)**:
  - Removed legacy `resume_parser_old.py` and `resume_parser_no_spacy.py`; removed NLTK/TextBlob dependency from `requirements.txt`.
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests -v` → **14 passed in 0.56s** (6 in `test_main.py`, 8 in `test_parser.py` covering full TXT resume, real PDF upload, DOCX with table layout, strict no-fabrication on sparse resume, bullet keyword boundary safety, scanned-empty PDF warning, invalid/empty file rejection, and legacy `/extract_resume`).
- **Phase 0 (2026-11-29)**:
  - `PYTHONPATH=backend/app backend/.venv/bin/pytest backend/app/tests/test_main.py -v` → **6 passed in 8.59s** (`test_home_route`, `test_about_route`, `test_health_route`, `test_validate_resume_rejects_non_pdf`, `test_validate_resume_accepts_pdf`, `test_analyze_job_description`).
  - Gemini key check (`google.genai.Client(api_key=...).models.list()`) → Reached `generativelanguage.googleapis.com` and returned `400 INVALID_ARGUMENT` (`API_KEY_INVALID`). User needs to replace `GEMINI_API_KEY` in `backend/.env` with a valid Gemini Free Tier key before Phase 2.
  - `cd frontend && npm install --no-audit --no-fund` → **exit 0** (644 packages installed).
  - `cd frontend && npm run build` → Next.js 15.3.1 compiled in 9.0s, then failed on pre-existing ESLint `@typescript-eslint/no-unused-vars` errors in mock/auth files (`app/actions/generate-pdf.ts`, `components/auth-provider.tsx`, `components/resume-builder/resume-rating.tsx`), which are scheduled to be replaced/removed in Phases 3 & 4.
