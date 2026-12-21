# BriefReady

**Turning Vague Requests into Clear, Actionable Project Briefs.**

> **CodeWarriors India 2026 | Team HackTitans**

BriefReady is an AI-powered project planning, evidence-locked requirement analysis, and scope clarification platform. Freelancers, developers, agencies, designers, and project managers paste informal client requests (from WhatsApp, email, or meeting notes) and immediately receive a structured, editable project brief with verbatim source evidence, a deterministic Scope Readiness Score, prioritized clarification questions, a deliverables checklist, and multi-page PDF export.

---

## 1. Problem Statement

Clients frequently send incomplete or informal project requests that omit deadlines, budgets, integrations, payment providers, content ownership, or acceptance criteria. This causes:

- Miscommunication between clients and builders
- Unclear scope and unexpected feature creep
- Inaccurate time and cost estimates
- Costly rework and delayed launches

## 2. Solution

BriefReady combines **Google Gemini AI** structured extraction with **deterministic Python validation and scoring engines** so every extracted requirement, score, and priority rating is transparent, editable, and grounded in the client's actual words.

---

## 3. Main Features

- **Professional Landing Page**: Hero preview (clearly marked sample data), How It Works, Features, Three Core Innovations, honest Privacy Notice, and Team info.
- **Unstructured Request Input**: 5,000-character limit, live counter, validation, Load Example button, Clear/Reset confirmation, duplicate submission guard, and error recovery.
- **Requirement Classification & Editing**: Confirmed, Unclear, and Missing items with search, status/category filters, inline edit, add, delete with undo, review toggles, and quick status reclassification.
- **Original Request Evidence Viewer**: Displays the full client message alongside verified highlighted quotes for the selected requirement.
- **Scope Readiness Score (0–100)**: Circular progress gauge, category breakdown bar chart (Recharts), N/A category exclusion with automatic weight normalization, and instant updates on edits synced with the backend.
- **Prioritized Clarification Questions**: Editable, answer-tracking, reorderable, filterable, copyable questions scored deterministically using scope, timeline, and cost impact.
- **Editable 19-Section Project Brief**: Separates facts from assumptions and `[Suggestion]` items, supports custom sections, print-friendly preview, and one-click copy.
- **Deliverables Checklist**: Explicit vs AI-suggested tagging, completion toggles, notes, custom items, and progress tracking.
- **Multi-Page PDF Export**: Browser-side vector PDF generated from the user's current edited state (jsPDF + AutoTable).
- **Session Persistence**: Saves active work safely inside browser `sessionStorage` with zero API keys stored on the frontend.
- **Transparent Fallback Mode**: If Gemini is unconfigured or temporarily unavailable, a clearly labelled heuristic analyzer keeps the app usable without pretending to be live AI output.

---

## 4. Three Core Innovations

### Innovation 1: Evidence-Locked Requirement Extraction
- Every `confirmed` or `unclear` requirement must include an exact quote verified against the normalized original client request in Python (`backend/app/core/validation.py`).
- `missing` requirements strictly enforce `evidence: null`.
- Unverified or hallucinated quotes are stripped and downgraded for manual review with visible warnings.
- Prompt-injection heuristics treat client requests strictly as untrusted data and detect negation conflicts.

### Innovation 2: Smart Scope Readiness Score
- Deterministic 0–100 completeness score across 7 weighted categories (`backend/app/core/scoring.py`):
  | Category | Weight |
  | --- | ---: |
  | Project Goal | 15 |
  | Pages / Screens | 20 |
  | Features | 20 |
  | Content | 10 |
  | Deadline | 15 |
  | Budget | 10 |
  | Definition of Done | 10 |
- Multipliers: **Confirmed = 1.0**, **Unclear = 0.5**, **Missing = 0.0**.
- Excluded (`N/A`) categories automatically normalize remaining applicable weights to 100.
- Bands: `0–39` Needs More Clarity, `40–69` Partially Ready, `70–89` Almost Ready, `90–100` Scope Ready.

### Innovation 3: Intelligent Question Prioritisation
- Formula (`backend/app/core/prioritization.py`):
  `Priority = (3 × Scope Impact) + (2 × Timeline Impact) + (2 × Cost Impact)` (each 0–3, max 21).
- Bands: **High (15–21)**, **Medium (8–14)**, **Low (0–7)**.
- Backend overrides any AI-suggested priority score and sorts questions highest impact first.

---

## 5. Technology Stack

- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS v4, React Router, Context API + `useReducer`, Lucide React, Recharts, Zod, jsPDF + jspdf-autotable, Vitest + React Testing Library.
- **Backend**: Python 3.11+ (tested on Python 3.15), FastAPI, Pydantic v2, Uvicorn, Google Gen AI Python SDK (`google-genai`), privacy-safe logging (request hash only), in-memory rate limiting, Pytest.
- **Deployment**: Vercel (Frontend), Render (Backend), GitHub (Source).

---

## 6. Folder Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── schemas/        # request.py, response.py, requirement.py
│   │   ├── routers/        # health.py, analysis.py
│   │   ├── services/       # gemini_service.py, analysis_service.py, fallback_service.py, brief_builder.py
│   │   └── core/           # scoring.py, prioritization.py, validation.py, security.py
│   ├── tests/              # pytest suite (21 tests)
│   ├── requirements.txt
│   ├── pytest.ini
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/     # common, landing, workspace, brief, checklist, questions, export
│   │   ├── context/        # BriefContext.tsx, briefReducer.ts
│   │   ├── data/           # demoData.ts (clearly labelled sample preview)
│   │   ├── hooks/          # useBrief.ts, useAnalysis.ts, useClipboard.ts
│   │   ├── pages/          # LandingPage.tsx, WorkspacePage.tsx, NotFoundPage.tsx
│   │   ├── services/       # api.ts
│   │   ├── types/          # brief.ts
│   │   ├── utils/          # scoring.ts, priority.ts, validation.ts, clipboard.ts, exportPdf.ts
│   │   └── test/           # Vitest + React Testing Library suite
│   ├── package.json
│   ├── vite.config.ts
│   ├── vercel.json
│   └── .env.example
├── render.yaml
├── SUBMISSION.md
└── README.md
```

---

## 7. Local Setup & Startup

### Backend (FastAPI)

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows (use cp on macOS/Linux)
# Set GEMINI_API_KEY in backend/.env (leave blank to test transparent fallback mode)

uvicorn app.main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs`.

### Frontend (React + Vite)

```bash
cd frontend
npm install
copy .env.example .env   # Windows (use cp on macOS/Linux)
# Ensure VITE_API_BASE_URL=http://localhost:8000

npm run dev
```

App runs at `http://localhost:5173`.

---

## 8. Environment Variables

### `backend/.env`
- `GEMINI_API_KEY` — Google Gemini API key (keep secret, never commit)
- `GEMINI_MODEL` — Model name (default: `gemini-2.5-flash`)
- `ALLOWED_ORIGINS` — Comma-separated CORS origins (e.g., `http://localhost:5173,https://your-app.vercel.app`)
- `RATE_LIMIT_PER_MINUTE` — Per-client sliding-window limit (default: `30`)
- `REQUEST_TIMEOUT_SECONDS` — Gemini timeout seconds (default: `45`)
- `MAX_REQUEST_CHARS` — Max request length (default: `5000`)

### `frontend/.env`
- `VITE_API_BASE_URL` — Deployed or local FastAPI base URL (default: `http://localhost:8000`)

---

## 9. API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns API status, app name, version, and whether Gemini is configured |
| `POST` | `/api/analyze` | Validates input, runs Gemini (or labelled fallback), verifies evidence, scores readiness & priorities, returns 19-section brief |
| `POST` | `/api/recalculate` | Recomputes deterministic Scope Readiness Score, breakdown, and counts for edited requirements and excluded categories |

---

## 10. Testing Commands

```bash
# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend tests
cd frontend
npm test

# Frontend production build check
npm run build
```

---

## 11. Deployment (Vercel + Render)

### Backend on Render
1. Push repository to GitHub (verify `.env` is ignored).
2. In Render, create a new **Blueprint** or **Web Service** using `render.yaml` (`rootDir: backend`).
3. Set `GEMINI_API_KEY` and `ALLOWED_ORIGINS` (your Vercel URL) in Render's environment variables.
4. Confirm `GET /health` returns `{"status": "ok", ...}`.

### Frontend on Vercel
1. Import the GitHub repository in Vercel.
2. Set **Root Directory** to `frontend`.
3. Add environment variable `VITE_API_BASE_URL` pointing to your Render backend URL.
4. `frontend/vercel.json` handles SPA route rewrites automatically.

---

## 12. Known Limitations

- Active workspace edits are stored in browser `sessionStorage` only (no database/cloud account sync yet).
- Rate limiting is per-process in-memory; multi-worker deployments should swap in Redis.
- Without a configured `GEMINI_API_KEY`, the backend runs in clearly labelled basic heuristic fallback mode.
- The frontend `scoring.ts` and `priority.ts` mirror backend formulas for instant feedback; `/api/recalculate` stays the authoritative backend source of truth.

---

## 13. Future Improvements (Round 3 Roadmap)

1. **Multi-Request Conflict Detection** — Compare multiple client messages or requirement updates to flag contradictory instructions, changed deadlines, and conflicting feature decisions with evidence from each source.
2. **Intelligent Clarification Refinement** — Feed recorded client answers back into the analysis to automatically update requirement statuses, brief sections, readiness score, and remaining open questions while preserving decision provenance.
3. **Scope Change Tracking** — Diff two project brief versions to highlight added, removed, and modified requirements, scope expansion, and newly introduced risks.

---

## 14. Team HackTitans

- **Dnyaneshwar Khillare**
- **Bhagwat Nagve**
- **Tanishka Chaudhari**
- **Shreya More**

*CodeWarriors India 2026*
