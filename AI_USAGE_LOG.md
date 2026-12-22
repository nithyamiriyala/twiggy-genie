# AI Usage Log

Honest log of AI-assisted work performed during the Twiggy Genie build.

## Phase 1 — Foundation, Dataset Inspection & Scaffold (2026-12-21)

- **Assistant:** Antigravity (Gemini Helium High)
- **Activities:**
  - Inspected workspace directory and local tool versions (Python, Node, npm, Git).
  - Wrote and ran a temporary Python script to analyze `dataset/twiggy_genie_v1/` (`restaurants.json`, `restaurants.csv`, `dishes.json`, `dishes.csv`, `intents.json`), checking schemas, field types, nulls, ranges, foreign-key integrity, JSON/CSV parity, and prompt-injection strings while treating all dataset content as untrusted data.
  - Caught discrepancies between the dataset README and actual data (`spice_level` 0–5 instead of 1–5, `price_band` 1–3 instead of 1–4, `Spice House 7` missing in Bengaluru, 62 `nonveg` dishes also carrying `egg` allergen, midnight-crossing `18:00-02:00` hours).
  - Created `.gitignore`, `.env.example` (placeholders only), clean project folders, and initialized Git (no remote, no backdated commits).
  - Created Python virtual environment (`backend/.venv`) and installed dependencies from `backend/requirements.txt`.
  - Scaffolded React + Vite + TypeScript frontend with Tailwind CSS and minimal health-check UI.
  - Wrote minimal FastAPI health-check app (`backend/app/main.py`) and pytest smoke tests (`tests/test_health.py`).
  - Drafted `README.md`, `ARCHITECTURE.md`, `TASKS.md`, and this `AI_USAGE_LOG.md`.
- **Verification Performed:**
  - `backend\.venv\Scripts\pytest.exe -v`: 3 passed in 0.66s, 0 warnings.
  - Live `uvicorn` health check: `GET /health` and `GET /api/health` both returned HTTP 200 OK.
  - `npm run build --prefix frontend`: `tsc -b && vite build` succeeded in 221ms.
  - `npm run lint --prefix frontend`: `oxlint` passed with 0 warnings and 0 errors (after refactoring `useEffect` in `frontend/src/App.tsx`).
  - `git check-ignore -v`: verified `.env`, `backend/.venv`, `frontend/node_modules`, `frontend/dist`, `.pytest_cache`, and `backend/app/__pycache__` are excluded.
  - **Pending:** Live Vite dev-server `/api/health` proxy verification was canceled and remains pending.
- **Unfinished Features:** Phases 2–6 (database schema/seeding, auth/JWT/Argon2, `/api/eval/token`, commerce policy enforcement, `/mcp` Streamable HTTP server, Gemini Genie runtime, full web UI, official 25+ intent evals, Vercel/Render deployment) have not been started.

## Phase 1 Checkpoint Commit & Secret Scan (2026-12-22)

- **Assistant:** Antigravity (Gemini Helium High)
- **Activities:**
  - Verified Git status, `.gitignore` rules (added `*.p12`, `*.pfx`, `credentials*.json`), and `.env.example` (placeholders only).
  - Ran a regex secret scan across all 47 candidate files (0 findings; no real `.env` or credential files present; no prior Git history).
  - Updated `README.md` and `AI_USAGE_LOG.md` to record actual Phase 1 progress and clearly mark unfinished features.
  - Staged project files and created the initial genuine commit on `main` to push to `https://github.com/nithyamiriyala/twiggy-genie`.
