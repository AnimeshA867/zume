# Zume — Visual Context Map

Last updated: 2026-11-29 (Phase 0)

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
| `backend/app/main.py` | FastAPI app (`extract_resume`, `analyze_job_description`, `match_resume_job`, `validate_resume`, `/health`). Fixed missing `WorkExperience`/`Education` import in Phase 0. | Phase 1–2: Add multi-format parsing endpoint, upgraded local JD/gap endpoints, and single-call Gemini `/api/tailor-resume`. |
| `backend/app/models.py` | Pydantic models (`ResumeInfo`, `ContactInfo`, `WorkExperience`, `Education`, `ResumeSection`, `JobDescriptionAnalysis`, `ResumeAnalysisResult`). | Phase 1–2: Add structured `CandidateProfile`, `ProjectEntry`, `GapReport`, `TailorRequest`, `TailorResponse`. |
| `backend/app/resume_parser.py` | PDF-only `pdfplumber` + regex/NLTK parser. | Phase 1: Upgrade to multi-format (PDF/DOCX/TXT) local parser with better section/entry heuristics & raw-text fallback. |
| `backend/app/resume_parser_no_spacy.py` | Legacy duplicate of `resume_parser.py`. | Phase 1: Confirm removal/cleanup with user. |
| `backend/app/resume_parser_old.py` | Legacy spaCy parser draft (unused). | Phase 1: Confirm removal/cleanup with user. |
| `backend/app/requirements.txt` | Updated in Phase 0 for Python 3.14 + `google-genai`. | — |
| `backend/app/dev-requirements.txt` | Includes `-r requirements.txt` and `pytest>=8.0.0`. | — |
| `backend/app/tests/test_main.py` | Phase 0 baseline API tests. | Expand per phase with parser, JD/gap, and anti-hallucination tests. |
| `backend/.env` | Contains `GEMINI_API_KEY` (uncommented in Phase 0) and empty `OPENAI_API_KEY`. Never commit or print values. | — |
| `backend/app/nltk_data/` | Local NLTK corpora (`corpora/`). | Verify/load offline in Phase 1 if needed. |

### Frontend (`frontend/`)
| File | Current Role & Status | Upcoming Phase Action |
|---|---|---|
| `frontend/app/layout.tsx` | Root layout with `Inter`, `Navbar`, `Footer`, `AuthProvider`, `Toaster`. | Phase 3: Editorial typography/palette + streamlined studio shell. |
| `frontend/app/page.tsx` | Generic SaaS landing page with broken `/placeholder.svg` refs. | Phase 3: Replace with direct entry or tailored studio entry per Editorial Split-Studio design. |
| `frontend/app/globals.css` | Tailwind + ProseMirror styles. | Phase 3–4: Add Editorial Split-Studio tokens and `@media print` vector PDF rules. |
| `frontend/app/resume-builder/page.tsx` | Main builder page with `localStorage` persistence, drag/drop, and mocked JD analysis. `onExtractPersonalDetails` not wired. | Phase 3: Rebuild into cohesive 3-step Editorial Split-Studio wired to real FastAPI backend. |
| `frontend/app/resume-builder/lib/defaultData.ts` | Default sample sections and personal details. | Phase 3: Align with `CandidateProfile` schema and clean empty/sample starter state. |
| `frontend/lib/types.ts` | TS interfaces (`PersonalDetailsType`, `ResumeSection`, `ResumeData`). | Phase 3: Expand to match backend `CandidateProfile`, `JDAnalysis`, `GapReport`, `TailoredResume`. |
| `frontend/components/resume-builder/resume-upload.tsx` | **MOCK**: hardcoded "John Doe" extraction. | Phase 3: Wire to real backend resume parser (`PDF/DOCX/TXT`). |
| `frontend/components/resume-builder/resume-rating.tsx` | **MOCK**: random `70–99%` score & generic bullets. | Phase 3: Replace with real local live Match & Gap Engine panel. |
| `frontend/components/resume-builder/personal-details.tsx` | **BUG**: `useState(initialDetails)` does not sync when parent `initialDetails` updates. | Phase 3: Fix controlled/synced state. |
| `frontend/components/resume-builder/resume-section.tsx` | **BUG**: `useState(content)` does not sync when parent `content` updates. | Phase 3: Fix controlled/synced state. |
| `frontend/components/resume-builder/resume-preview.tsx` | HTML preview applying `resumeTemplates` styles via DOM ref. | Phase 3–4: Upgrade templates + print-safe layout. |
| `frontend/components/resume-builder/rich-text-editor.tsx` | TipTap editor (bold, italic, lists, highlight, link). | Phase 3: Keep/refine inside studio editor. |
| `frontend/components/resume-builder/template-selector.tsx` | Modal choosing `modern`, `classic`, or `minimal` (uses `/placeholder.svg`). | Phase 3: Replace broken placeholders with live mini previews. |
| `frontend/components/resume-builder/image-upload.tsx` | Client-side base64 profile photo uploader (2MB limit). | Phase 3: Integrate cleanly (optional photo toggle). |
| `frontend/components/resume-templates.tsx` | Template style definitions (`modern`, `classic`, `minimal`). | Phase 3–4: Refine ATS-clean typographic templates. |
| `frontend/components/auth-provider.tsx`, `navbar.tsx`, `app/auth/*` | Mock `localStorage` auth + broken `/dashboard` link + Next 15 `useSearchParams` Suspense issue. | Phase 3: Remove fake auth gate from PDF/builder flow. |
| `frontend/app/actions/generate-pdf.ts`, `app/api/download/[filename]/route.ts` | **MOCK**: returns hardcoded 1-line `"Zume Resume"` PDF; Next 15 `params` type issue. | Phase 4: Replace with `@media print` vector PDF export. |
| `frontend/components/hero-3d.tsx` | Unused Three.js component. | Phase 3: Remove or keep unused out of main bundle. |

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
