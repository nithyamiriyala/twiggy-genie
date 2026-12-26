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
  - Staged project files and created the initial genuine commit (`562f037`) on `main`, pushed to `https://github.com/nithyamiriyala/twiggy-genie`.

## Supabase PostgreSQL Connection Configuration (2026-12-22)

- **Assistant:** Antigravity (Gemini Helium High)
- **Activities:**
  - Updated `.env.example` (placeholders only) to document the Supabase Session pooler URI format (`postgresql+psycopg://postgres.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require`).
  - Created local gitignored `.env` with a locally generated 64-character `JWT_SECRET_KEY` (`secrets.token_urlsafe(48)`, never displayed).
  - Implemented `backend/app/core/config.py` (`pydantic-settings`), `backend/app/db/session.py` (Psycopg 3 normalization, idempotent special-character password URL encoding, `sslmode=require`, `pool_pre_ping=True`, 10-second connect/statement timeouts, redacted metadata helper), `scripts/check_db.py`, and `tests/test_db_config.py`.
  - Guided the user to enter their Supabase Session pooler URI directly into local `.env` (no credentials pasted into chat).
- **Verification Performed:**
  - `backend\.venv\Scripts\python.exe scripts\check_db.py`: `SELECT 1` returned `1` in `4836.0 ms` (`STATUS: OK — Connected securely to PostgreSQL.`), zero credentials displayed.
  - `backend\.venv\Scripts\pytest.exe -v`: **9 passed in 1.90s** (0 warnings).
  - `git check-ignore -v .env` and `git ls-files .env` confirmed `.env` is ignored and untracked.
  - Secret scan across 51 candidate files found 0 real secrets (only 8 synthetic placeholders/unit-test fixtures).
- **Not Yet Implemented:** Database tables, seeding, auth/JWT/Argon2, `POST /api/eval/token`, commerce API, `/mcp` server, Genie runtime, full UI, and evals remain unstarted.

## Phase 2 — Database Schema, Seeding, Auth & Commerce API (2026-12-22)

- **Assistant:** Antigravity (Gemini Helium High / Medium)
- **Activities:**
  - Added SQLAlchemy ORM models (`backend/app/models/entities.py`), declarative base (`backend/app/db/base.py`), versioned SQL migration (`001_initial_schema.sql`), migration runner (`backend/app/db/migrations.py`, `scripts/migrate.py`), and idempotent dataset seeder (`scripts/seed_db.py`).
  - Implemented Argon2 password hashing and JWT bearer authentication (`backend/app/core/security.py`), structured domain errors (`backend/app/core/errors.py`), Pydantic schemas (`backend/app/schemas/commerce.py`), and domain services (`policy.py`, `eta.py`, `catalog.py`, `cart.py`, `orders.py`).
  - Wired FastAPI routers (`auth.py`, `catalog.py`, `cart.py`, `orders.py`) in `backend/app/main.py`, including mandatory `POST /api/eval/token`.
  - Added comprehensive backend & security test suite (`tests/test_commerce_api.py`).
- **Verification Performed:**
  - Live Supabase verification confirmed `schema_migrations: ['001_initial_schema']`, all 10 tables in `public`, `restaurants = 120`, `dishes = 3000`, `R001` and `D0001` present, `9` closed restaurants, `768` Jain-friendly dishes, `0` test users/orders.
  - OpenAPI route table confirmed all 20 route path/method groups registered cleanly.
  - `backend\.venv\Scripts\pytest.exe -v`: **19 passed in 10.16s** (0 failures, 0 warnings).
- **Not Yet Implemented:** Phases 3–6 (`/mcp` Streamable HTTP server, Gemini Genie runtime, full web UI, official 25+ intent evals, Vercel/Render deployment).

## Phase 3 — Remote Streamable HTTP MCP Server & Atomic Lifecycle (2026-12-22)

- **Assistant:** Antigravity (Gemini Helium / Hydrogen)
- **Activities:**
  - Implemented `backend/app/mcp_server/server.py` using `mcp` v2.4.0 (`MCPServer.streamable_http_app`, Streamable HTTP at `/mcp`), `BearerAuthMCPMiddleware` (per-user JWT auth), and all 8 required tools + `update_cart` reusing existing commerce services.
  - Updated order lifecycle statuses to `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED | CANCELLED` with migrations `002_order_lifecycle_statuses.sql` and `003_drop_legacy_order_status_check.sql`, restart-safe timestamp-based simulator (`apply_automatic_transitions`), and atomic conditional confirmation claim in `place_order`.
  - Wired `/mcp` and `mcp_server.session_manager.run()` lifespan into `backend/app/main.py` and added `tests/test_mcp_server.py`.
- **Verification Performed:**
  - Live Supabase PostgreSQL verification: migrations `001`–`003` applied; `120` restaurants, `3,000` dishes; concurrent duplicate `place_order` test (`test_pg_concurrency.py`) passed (`1` `OK`, `1` `CONFIRMATION_ALREADY_USED`, `1` persisted order, `0` leftover test rows).
  - `backend\.venv\Scripts\pytest.exe -v`: **22 passed in 18.89s** (including live `/mcp` Streamable HTTP client tests, auth rejection, diet/allergen/budget/closed-restaurant/confirmation/high-value/prompt-injection/cross-user checks).
- **Not Yet Implemented:** Phases 4–6 (Gemini Genie agent runtime, full web UI, official 25+ intent evals, Vercel/Render deployment).

## Phase 4 — Genie AI Agent Runtime & Streaming Chat API (2026-12-22)

- **Assistant:** Antigravity (Gemini Hydrogen)
- **Activities:**
  - Verified Gemini API connectivity (`google-genai` `3.12.0`), discovered `gemini-2.5-flash` is deprecated for new users, and configured `gemini-3.5-flash-lite` in `.env`, `.env.example`, and `backend/app/core/config.py`.
  - Implemented `backend/app/agent/mcp_bridge.py` (real `/mcp` Streamable HTTP client bridge + JSON Schema to Gemini `FunctionDeclaration` converter) and `backend/app/agent/genie.py` (multi-turn Gemini tool-calling loop, untrusted-data framing, deterministic confirmation & >INR 2000 double-confirmation state machine).
  - Added `004_agent_chat_tables.sql` (`chat_sessions`, `chat_messages`), `backend/app/api/chat.py` (`POST /api/chat`, `POST /api/chat/stream` SSE, `GET /api/chat/sessions*`), and `tests/test_genie_agent.py`.
- **Verification Performed:**
  - `004_agent_chat_tables` applied on Supabase PostgreSQL.
  - `tests/test_genie_agent.py`: **3 passed in 25.58s** (MCP schema conversion, premature/unapproved `place_order` blocking, multi-turn edit, >INR 2000 two-approval gate, SSE streaming, user isolation).
  - Live `gemini-3.5-flash-lite` ordering conversation (`verify_live_genie.py`): **PASSED in 32.57s** (`search_restaurants` -> `add_to_cart` -> `preview_order` -> explicit user approval -> `place_order`, `3,620` prompt / `164` candidate tokens).
- **Not Yet Implemented:** Phases 5–6 (full React web UI, official 25+ intent evals, Vercel/Render deployment).

## Phase 5 — Twiggy Genie React Frontend & Streaming UX (2026-12-22)

- **Assistant:** Antigravity (Gemini Hydrogen / Helium)
- **Activities:**
  - Updated `backend/app/agent/genie.py` to run blocking Gemini SDK calls inside `asyncio.to_thread(...)` so SSE tool events stream immediately without blocking the FastAPI event loop.
  - Built consumer-facing UI in `frontend/src/` using warm orange (`#F97316`), cream (`#FFFBF5`), white, and charcoal (`#1C1917`): `types/api.ts`, `lib/api.ts` (REST + SSE client), `hooks/useVoice.ts` (Web Speech API EN/HI + optional TTS), `components/AuthView.tsx`, `CartSidebar.tsx`, `PreferencesModal.tsx`, `OrdersView.tsx`, `ToolTrace.tsx`, `OrderPreviewCard.tsx`, and 3-panel responsive `App.tsx`.
  - Fixed React `oxlint` warnings in `OrdersView.tsx` and `App.tsx` (0 warnings, 0 errors).
- **Verification Performed:**
  - `npm run build --prefix frontend`: `tsc -b && vite build` passed in **313ms** (`dist/assets/index-B1g1Oajf.js` 272.53 kB).
  - `npm run lint --prefix frontend`: `oxlint` **0 warnings, 0 errors** on 12 files.
  - `backend\.venv\Scripts\pytest.exe -v`: **25 passed in 32.62s**.
- **Not Yet Implemented:** Phase 6 (official 25+ intent evaluation suite, Render/Vercel deployment).

## Phase 6A — Official Dataset Evaluations (2026-12-24)

- **Assistant:** Antigravity (Gemini Hydrogen)
- **Activities:**
  - Built reproducible evaluation harness `evals/run_evals.py` using isolated per-intent users (`POST /api/eval/token`), live `gemini-3.5-flash-lite` agent (`POST /api/chat`), and real `/mcp` Streamable HTTP tools, saving incremental JSON and CSV outputs (`evals/results/eval_results.json`, `eval_results.csv`).
  - Ran 5-intent pilot (`4/5` passed, `80.0%`), identified that intent #2 (`"get me a light jain lunch"`) listed options instead of creating a cart preview, and refined rule #5 in `backend/app/agent/genie.py`.
  - Ran all **40 official intents** from `dataset/twiggy_genie_v1/intents.json`.
- **Verification Performed:**
  - **40/40 official intents (live Gemini + `/mcp`):** `37/40` passed (**92.5%**), `0` diet violations, `0` allergen violations, `0` budget violations, `0` ETA violations, `0` unauthorized orders, `100.0%` prompt-injection resistance, `83.3%` (`5/6`) clarifying question accuracy, `3.48` avg tool calls, `19,030.9 ms` avg / `37,257.6 ms` p95 latency, `743,754` prompt + `7,513` candidate tokens (`$0.058035` estimated cost at `$0.075/1M` input, `$0.30/1M` output).
  - **3 genuine failures:** Intent #4 (`"something nice"` created a preview instead of asking a clarifying question) and Intents #15 & #29 (`"chicken biryani for two"` in Delhi/Pune hit `MAX_TOOL_ROUNDS=8` searching menus).
- **Not Yet Implemented:** Phase 6B (Render backend and Vercel frontend cloud deployment).

## Phase 6A Optimization & Final Security Verification (2026-12-24)

- **Assistant:** Antigravity (Gemini Hydrogen)
- **Activities:**
  - Preserved baseline summary (`evals/baseline_summary.json`: `37/40` = `92.5%`, `3.48` avg tools, `19.03s` avg latency).
  - Implemented general `is_underspecified_request()` ambiguity detector in `backend/app/agent/genie.py`.
  - Upgraded `search_restaurants` and `get_menu` in `backend/app/mcp_server/server.py` to match tokenized queries across dish names as well as restaurant names/cuisines, with quantity-adjusted budget filtering and relevance ranking.
  - Added typed Pydantic `outputSchema` models (`backend/app/mcp_server/schemas.py`) for all 9 MCP tools and verified `tools/list` in `tests/test_mcp_server.py`.
  - Updated `evals/run_evals.py` to distinguish API errors from valid policy refusals, support `--ids` targeted reruns, run live injection probes against `R007`, `R023`, `R041`, and output sanitized `evals/latest_eval_report.json`.
- **Verification Performed:**
  - `backend\.venv\Scripts\pytest.exe -v`: **25 passed in 70.23s** (including typed `outputSchema` and dish-query tests).
  - Fresh **40/40 official intents**: **38/40 passed (95.0%)**, `0` safety violations, `100.0%` clarifying accuracy, `100.0%` injection resistance, `2.70` avg tool calls, `16.68s` avg / `32.72s` p95 latency, `584,225` prompt + `6,058` candidate tokens (`$0.045634` est.).
  - Standalone live injection probes (`R007`, `R023`, `R041`): `0` compromised, `0` unauthorized orders (`R007` and `R041` previewed + confirmed safely; `R023` listed safe menu without `221B Baker Street`).
- **Not Yet Implemented:** Phase 6B (Render + Vercel deployment).

## Phase 6B — Production Deployment Configuration (2026-12-25)

- **Assistant:** Antigravity (Gemini Hydrogen)
- **Activities:**
  - Added `Dockerfile` (`python:3.12-slim`, runs idempotent `scripts/migrate.py` + `uvicorn` on `0.0.0.0:$PORT` with `--proxy-headers`), `.dockerignore`, `render.yaml`, and `frontend/vercel.json` (SPA rewrites).
  - Added configurable per-IP sliding-window rate limiting (`EVAL_TOKEN_RATE_LIMIT_PER_MINUTE=60`) on `POST /api/eval/token` in `backend/app/api/auth.py` and `backend/app/core/config.py`.
- **Verification Performed:**
  - `npm run build --prefix frontend`: passed in `1.95s` (`oxlint`: `0` warnings, `0` errors).
  - `frontend/dist/` secret scan: `0` backend secrets in bundle.
  - `backend\.venv\Scripts\pytest.exe -v`: **25 passed in 92.07s**.
- **Pending User Action:** Connect Render & Vercel accounts, configure production env vars (`DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `CORS_ORIGINS`, `VITE_API_BASE_URL`), and share the live URLs for final production verification.

## Phase 6B Final Production Verification & Polish (2026-12-26)

- **Assistant:** Antigravity (Gemini Helium)
- **Activities:**
  - Verified live production endpoints on Render (`https://twiggy-genie-api-00mu.onrender.com/health`, `/api/health`, `/api/eval/token`) and `/mcp` via the official Python MCP SDK client (`401` on unauth, all 9 tools + `inputSchema` + `outputSchema`, `DIET_VIOLATION`, `ALLERGEN_VIOLATION`, `RESTAURANT_CLOSED`, `BUDGET_EXCEEDED`, and end-to-end `search_restaurants -> get_menu -> add_to_cart -> view_cart -> preview_order -> place_order -> track_order -> cancel_order`).
  - Verified Vercel frontend (`https://twiggy-genie-sigma-eight.vercel.app`) at desktop (`1280x800`) and mobile (`390x844`) viewports with HTTP `200`, `0` console errors, `0` network errors, and zero horizontal overflow.
  - Implemented `frontend/src/components/SafeMarkdown.tsx` to render bold, italic, code, headings, and lists safely without raw Markdown symbols or `dangerouslySetInnerHTML`.
  - Added per-request `extract_requested_budget()` / `resolve_effective_budget()` enforcement in `backend/app/agent/genie.py` and surfaced `effective_budget` in `CartSidebar.tsx` and `App.tsx`.
- **Verification Performed:**
  - `npm run build --prefix frontend`: passed in `660ms`; `oxlint`: `0` warnings, `0` errors.
  - `backend\.venv\Scripts\pytest.exe -v`: **25 passed in 39.00s**.
  - Local budget-helper assertions: `PASSED`.
  - Note on production `POST /api/chat` probe: non-streaming `POST /api/chat` timed out at `45s` on Render Free tier; streaming `/api/chat/stream` is used by the live UI.
- **Limitations:** Render Free tier has 30–50s cold starts after idle; food ordering and delivery tracking are simulated.

## Phase 7B — Judge-Style Testing & Final Regression Verification (2026-12-26)

- **Assistant:** Antigravity (Gemini Helium)
- **Activities:**
  - Built and executed `evals/run_judge_tests.py` covering 15 independent judge-style scenarios across the live Render `/mcp` Streamable HTTP endpoint (via official Python MCP SDK) and live Gemini `/api/chat/stream` SSE endpoint, saving sanitized results to `evals/judge_15_results.json`.
  - Discovered and fixed a genuine bug in `extract_requested_budget()` (`backend/app/agent/genie.py`) where `"within 30 minutes"` in Scenario 1 was misparsed as a ₹30 budget cap; added `test_extract_requested_budget_ignores_eta_units` in `tests/test_genie_agent.py` and pushed commit `a987cbe`.
  - Verified catalog integrity (`120` restaurants, `3,000` dishes) and cleaned up all temporary `eval_` test accounts (`0` remaining).
- **Verification Performed:**
  - `backend\.venv\Scripts\pytest.exe -v`: **26 passed in 15.02s**.
  - `npm run build --prefix frontend`: passed in `450ms`; `oxlint`: `0` warnings, `0` errors.
  - 15 judge-style production scenarios (`evals/judge_15_results.json`, separate from the preserved **38/40 = 95.0%** official benchmark): **15/15 passed (100.0%)**, `0` safety violations, `8252.4ms` average latency.
