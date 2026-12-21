# BriefReady — CodeWarriors India 2026 (Round 2 Submission Summary)

**Team:** HackTitans  
**Members:** Dnyaneshwar Khillare, Bhagwat Nagve, Tanishka Chaudhari, Shreya More  
**Tagline:** Turning Vague Requests into Clear, Actionable Project Briefs.  
**Hero Heading:** Know What to Ask Before You Build.

---

## Deployment & Repository Links

- **Live Frontend URL (Vercel):** _To be filled after Vercel deployment_
- **Live Backend URL (Render):** _To be filled after Render deployment_
- **Public GitHub Repository:** _To be filled after pushing to GitHub_

---

## Completed Features (Implemented & Verified)

1. **End-to-End FastAPI + React/TypeScript Application**: Complete full-stack architecture with typed request/response contracts, CORS restriction, security headers, rate limiting, and privacy-safe logging (request hash only, never raw client text).
2. **Google Gemini AI Integration (`google-genai` SDK)**: Structured JSON analysis with strong system prompt separation treating client requests strictly as untrusted data, bounded retries, timeout handling, and Pydantic validation.
3. **Transparent Fallback Analyzer**: Heuristic evidence-locked fallback mode when Gemini is unavailable or unconfigured, clearly marked `processing_mode: "fallback"` with a visible UI banner.
4. **Innovation 1 — Evidence-Locked Requirement Extraction**: Normalizes and verifies every `confirmed`/`unclear` quote against the original client request, enforces `null` evidence on `missing` items, detects negation conflicts, and flags prompt-injection signals.
5. **Innovation 2 — Smart Scope Readiness Score**: Deterministic Python scoring engine (`0–100`) across 7 weighted categories with `N/A` category exclusion normalization and instant recalculation synced via `POST /api/recalculate`.
6. **Innovation 3 — Intelligent Question Prioritisation**: Deterministic `(3×Scope) + (2×Timeline) + (2×Cost)` formula (`0–21`) with High/Medium/Low bands, sorting, manual reordering, editing, and client answer tracking.
7. **Interactive Workspace**: Full CRUD on requirements (with undo delete), search & filters, sticky Original Request Evidence Viewer with quote highlighting, 19-section editable Project Brief + print preview, Deliverables Checklist with progress bar, and copy-to-clipboard buttons.
8. **Multi-Page Vector PDF Export**: Generates a branded, paginated PDF containing the user's latest edited data (jsPDF + jspdf-autotable).
9. **Session Persistence**: Preserves active session edits across tab switches and page refreshes via `sessionStorage`.

---

## Architecture Notes

- **State Management**: Single canonical React Context + `useReducer` (`BriefContext.tsx`, `briefReducer.ts`).
- **Security**: Backend-only `GEMINI_API_KEY`, input sanitization & 5,000-character limit, prompt-injection detection, negation-conflict downgrade, no raw HTML rendering, safe error responses without stack traces.
- **No Unnecessary Auth/DB**: Kept intentionally lightweight with `sessionStorage` so judges can test the full workflow in a fresh browser session with zero sign-in friction.

---

## Round 3 Planned Improvements (Not Yet Implemented)

1. **Multi-Request Conflict Detection**: Compare multiple client messages across WhatsApp/email threads to detect contradictions with side-by-side source evidence.
2. **Intelligent Clarification Refinement**: Automatically promote answered clarification questions into updated requirements, brief sections, deliverables, and recalculated readiness scores.
3. **Scope Change Tracking**: Version comparison view showing added/removed/modified requirements, score deltas, and emerging risks between brief revisions.

---

## Pre-Submission Checklist

- [ ] Add real `GEMINI_API_KEY` to Render environment variables (never commit `.env`).
- [ ] Deploy backend to Render and verify `GET /health`.
- [ ] Deploy `frontend/` to Vercel with `VITE_API_BASE_URL` set to the Render URL.
- [ ] Add deployed URLs and public GitHub repo URL above.
- [ ] Test full end-to-end flow + PDF export in an incognito browser session.
