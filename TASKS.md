# Twiggy Genie — Task Tracker

**Timeline:** 2-day coding challenge build  
**Current Phase:** Phase 6B complete (Production deployed & verified on Vercel + Render + Supabase)

## Phase 1: Foundation & Inspection
- [x] Inspect workspace and installed software
- [x] Locate and inspect supplied `dataset/twiggy_genie_v1/` dataset (schema, types, ranges, parity, prompt injections, intent anomalies)
- [x] Create clean project folder structure (`backend/`, `frontend/`, `dataset/`, `evals/`, `tests/`, `scripts/`)
- [x] Create `.gitignore` before handling secrets and `.env.example` with placeholders only
- [x] Initialize local Git repository (no remote created, no fabricated commits)
- [x] Set up Python virtual environment (`backend/.venv`) and install backend dependencies
- [x] Initialize React + Vite + TypeScript + Tailwind CSS frontend
- [x] Create `README.md`, `ARCHITECTURE.md`, `AI_USAGE_LOG.md`, and `TASKS.md`
- [x] Create minimal backend and frontend health-check endpoints/UI and verify locally *(backend pytest + live `/health` & `/api/health` + frontend build/lint passed; live Vite `/api/health` proxy verification pending)*

## Phase 2: Database, Auth & Commerce API (Complete)
- [x] Configure Supabase PostgreSQL Session pooler connection (`backend/app/core/config.py`, `backend/app/db/session.py`, `scripts/check_db.py`) and verify `SELECT 1` (4836.0 ms)
- [x] Define SQLAlchemy models (`users`, `restaurants`, `dishes`, `carts`, `cart_items`, `order_confirmations`, `orders`, `order_events`, `order_items`) and versioned migration (`001_initial_schema.sql`)
- [x] Write and run idempotent seed script (`scripts/seed_db.py`) preserving `R001`–`R120` (120 restaurants) and `D0001`–`D3000` (3,000 dishes)
- [x] Implement Argon2 password hashing, JWT auth, user registration/login, and profile update (`backend/app/core/security.py`, `backend/app/api/auth.py`)
- [x] Implement mandatory `POST /api/eval/token`
- [x] Implement deterministic policy enforcement (`backend/app/services/policy.py`, `cart.py`, `orders.py`, `eta.py`, `catalog.py`)
- [x] Implement cart, confirmation token invalidation, preview, high-value confirmation, place, track, advance, and cancel endpoints
- [x] Verify backend & security pytest suite (**19 passed in 10.16s**)

## Phase 3: Remote MCP Server (Complete)
- [x] Mount official Python MCP SDK (`2.4.0`) server with Streamable HTTP at `/mcp` and FastAPI `lifespan`
- [x] Enforce per-user JWT bearer authentication on `/mcp` (`BearerAuthMCPMiddleware`)
- [x] Expose all 8 required tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) plus `update_cart` for multi-turn edits
- [x] Align lifecycle (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED` | `CANCELLED`) with restart-safe automatic simulator and atomic confirmation consumption (`002`, `003` migrations)
- [x] Verify live `/mcp` Streamable HTTP client tests (**22 passed in 18.89s**) and live Supabase PostgreSQL concurrency test

## Phase 4: Genie Agent Runtime (Complete)
- [x] Integrate Gemini API (`google-genai` `3.12.0`, `gemini-3.5-flash-lite`) calling real `/mcp` Streamable HTTP tools (`backend/app/agent/mcp_bridge.py`, `genie.py`)
- [x] Persist multi-turn conversation memory & confirmation state (`004_agent_chat_tables.sql`, `ChatSession`, `ChatMessage`)
- [x] Expose `POST /api/chat`, `POST /api/chat/stream` (SSE with visible `tool_call`, `tool_result`, `preview`, `order`, `message`, `done` events), and `GET /api/chat/sessions*`
- [x] Enforce deterministic confirmation gate, untrusted-data framing, explicit approval before `place_order`, and 2-turn approval for >INR 2000 orders
- [x] Verify agent pytest suite (`tests/test_genie_agent.py`) + live Gemini ordering conversation (`32.57s`)

## Phase 5: Frontend Web App (Complete)
- [x] Build signup/login/onboarding (`AuthView.tsx`), preferences editor (`PreferencesModal.tsx`), and session-expiry handling
- [x] Build 3-panel responsive layout (`App.tsx`) with mobile navigation & cart drawers
- [x] Build live SSE Genie chat (`api.ts`, `ToolTrace.tsx`, `OrderPreviewCard.tsx`) with non-blocking `asyncio.to_thread` Gemini calls
- [x] Build live `CartSidebar.tsx` and simulated order lifecycle tracker (`OrdersView.tsx`) with cancellation
- [x] Add browser voice ordering (`useVoice.ts`, English/Hindi + optional TTS)
- [x] Verify `tsc -b && vite build` (`313ms`), `oxlint` (`0 warnings, 0 errors`), and backend `pytest` (**25 passed in 32.62s**)

## Phase 6: Evaluations, Polish & Deployment (6A Complete, 6B Pending)
- [x] Build eval runner in `evals/run_evals.py` with incremental JSON/CSV saving (`evals/results/eval_results.json`, `eval_results.csv`) and `--resume` support
- [x] Run 5-intent pilot (`4/5` passed) -> ran baseline 40-intent eval (**37/40 = 92.5%**) -> added `is_underspecified_request`, dish-level `search_restaurants` ranking + `quantity` budget filter, and typed MCP `outputSchema` (`schemas.py`) -> ran fresh **40-intent eval (38/40 = 95.0%, 100% clarifying accuracy, 2.70 avg tool calls, 16.68s avg latency, 0 safety violations)** + live `R007`/`R023`/`R041` injection probes (0 compromised)
- [x] Verify all 25 regression tests (`pytest`)
- [x] Prepare Render backend (`Dockerfile`, `.dockerignore`, `render.yaml`) and Vercel frontend (`frontend/vercel.json`) deployment configs + `POST /api/eval/token` rate limit
- [x] Connect Render & Vercel accounts, set env vars, and verify live production URLs (`twiggy-genie-sigma-eight.vercel.app`, `twiggy-genie-api-00mu.onrender.com`, `/mcp`), desktop/mobile responsiveness, `SafeMarkdown` rendering, and per-request `effective_budget` enforcement

## Phase 7: Judge-Style & Final Regression Verification (7B Complete)
- [x] Run 15 independent judge-style production scenarios (`evals/run_judge_tests.py` -> `evals/judge_15_results.json`) against Render `/mcp` and `/api/chat/stream`: **15/15 passed (100.0%)**, `0` safety violations, `8252.4ms` avg latency (separate from the official **38/40 = 95.0%** dataset benchmark)
- [x] Fix `extract_requested_budget()` regex in `backend/app/agent/genie.py` so ETA phrases like `"within 30 minutes"` are not misparsed as a ₹30 budget cap; add unit test `test_extract_requested_budget_ignores_eta_units`
- [x] Re-run backend regression suite (`pytest`): **26 passed in 15.02s**
- [x] Verify frontend `tsc -b && vite build` (`450ms`) and `oxlint` (`0 warnings, 0 errors`)
- [x] Verify Supabase catalog (`120` restaurants, `3,000` dishes) and clean up all temporary `eval_` test users (`remaining eval users: 0`)
