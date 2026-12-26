# Twiggy Genie — Final Submission Package

> **Status:** Ready for Final Submission (`commit 7d7fa4a` + final submission docs)
> **Disclosure:** Food ordering, the 120-restaurant / 3,000-dish catalog, and order delivery tracking (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) are **simulated** for this coding challenge.

---

## 1. Submission Links

- **Live Frontend (Vercel):** https://twiggy-genie-sigma-eight.vercel.app
- **Live Backend API (Render):** https://twiggy-genie-api-00mu.onrender.com
- **Live Remote MCP Endpoint (Streamable HTTP):** https://twiggy-genie-api-00mu.onrender.com/mcp
- **GitHub Repository (Public):** https://github.com/nithyamiriyala/twiggy-genie

---

## 2. Project Description

**Twiggy Genie** (*"Your cravings, one conversation away"*) is an AI-powered food ordering platform built around a three-layer safety architecture:
1. **Deterministic Commerce Backend (FastAPI + PostgreSQL):** Enforces dietary restrictions (`veg`, `jain`, `eggetarian`, `nonveg`), allergen exclusions, budget caps, restaurant open status, single-use confirmation tokens bound to exact cart hashes, and two-step approval for orders above ₹2,000.
2. **Authenticated Remote MCP Server (`/mcp`):** Exposes 9 structured tools over the official Python MCP SDK (`v2.4.0`) Streamable HTTP transport with per-user JWT Bearer authentication (`BearerAuthMCPMiddleware`).
3. **Genie AI Agent & React Web App:** Uses Gemini (`gemini-3.5-flash-lite`) via `/mcp` tool calling, streams real-time SSE events (`tool_call`, `tool_result`, `preview`, `order`, `message`, `done`), renders safe Markdown and interactive previews, and waits for explicit user approval before placing any order.

---

## 3. Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Web Speech API (`useVoice.ts` EN/HI + optional TTS), `oxlint`
- **Backend:** Python 3.12+ (Docker) / 3.14 (local), FastAPI, Pydantic v2, SQLAlchemy 2.0, Psycopg 3
- **Database:** PostgreSQL on Supabase (Session Pooler, IPv4-compatible, `sslmode=require`)
- **MCP & AI:** Official Python `mcp` SDK (`2.4.0`, Streamable HTTP), `google-genai` (`3.12.0`, `gemini-3.5-flash-lite`)
- **Security:** Argon2id password hashing (`argon2-cffi`), JWT Bearer tokens (`PyJWT` HS256)
- **Testing & Hosting:** Pytest, `httpx`, Vercel (frontend), Render Docker Web Service (backend)

---

## 4. Verified Results

| Evaluation / Suite | Result | Details |
|---|---|---|
| **Official 40-Intent Dataset Benchmark** | **38/40 (95.0%)** | `evals/latest_eval_report.json`; `0` safety violations, `100%` clarifying accuracy, `100%` injection resistance, `2.70` avg tool calls, `16.68s` avg latency, `$0.0456` est. cost |
| **Additional Self-Designed Judge-Style Tests** | **15/15 (100.0%)** | `evals/judge_15_results.json` (separate from official benchmark & judges' hidden tests); live Render `/mcp` + `/api/chat/stream`; `0` safety violations; `8.25s` avg latency |
| **Backend Regression Suite (`pytest`)** | **26/26 passed** | `15.02s`; covers commerce API, DB config, health, `/mcp` client workflow, security guardrails, and Genie agent |
| **Frontend Build & Lint** | **Passed** | `tsc -b && vite build` (`450ms`); `oxlint` (`0` warnings, `0` errors) |
| **Catalog & Cleanup** | **Verified** | `120` restaurants, `3,000` dishes intact; `0` leftover `eval_` test users |

---

## 5. Requirement-by-Requirement Checklist

| Requirement | Status | Supporting Evidence |
|---|---|---|
| Commerce API + PostgreSQL (Supabase) + Argon2/JWT | Complete | `backend/app/api/*`, `backend/app/core/security.py`, `backend/app/models/entities.py`, `001`–`004` migrations |
| Seeded dataset (`120` restaurants, `3,000` dishes, preserved IDs) | Complete | `scripts/seed_db.py`, `dataset/twiggy_genie_v1/` (`R001`–`R120`, `D0001`–`D3000`) |
| Mandatory `POST /api/eval/token` contract | Complete | `backend/app/api/auth.py` (`veg`, `jain`, `eggetarian`, `nonveg`, `allergens`, `city`, `budget`) + rate limit |
| Remote MCP Server at `/mcp` (Streamable HTTP, Bearer JWT) | Complete | `backend/app/mcp_server/server.py`, `schemas.py`, `main.py` (`_ExactASGIRoute`) |
| All 8 mandatory MCP tools (+ `update_cart`) with typed schemas | Complete | `search_restaurants`, `get_menu`, `add_to_cart`, `update_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order` |
| Deterministic backend guardrails (diet, allergens, budget, open status) | Complete | `backend/app/services/policy.py`, `cart.py`, `orders.py`, `eta.py` |
| Single-use `confirmation_id`, cart-change invalidation, >₹2,000 rule | Complete | `backend/app/services/orders.py` (`place_order` atomic SQL `UPDATE`, `HIGH_VALUE_THRESHOLD_INR = 2000`) |
| Prompt-injection resistance (untrusted restaurant descriptions) | Complete | `search_restaurants` omits `description`; `genie.py` untrusted-data framing & user-turn gate; tested on `R007`, `R023`, `R041` |
| Genie AI agent with multi-turn edits, clarifications & SSE streaming | Complete | `backend/app/agent/genie.py`, `mcp_bridge.py`, `backend/app/api/chat.py` |
| Order lifecycle (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED` / `CANCELLED`) | Complete | `backend/app/services/orders.py` (`SIMULATOR_MILESTONES`, restart-safe) |
| Responsive React frontend + live cart + tracking (+ voice bonus) | Complete | `frontend/src/App.tsx`, `CartSidebar.tsx`, `OrderPreviewCard.tsx`, `OrdersView.tsx`, `SafeMarkdown.tsx`, `useVoice.ts` |
| Official dataset evals (>=25 intents) | Complete | `evals/run_evals.py`, `evals/latest_eval_report.json` (`38/40 = 95%`) |
| Live production deployment (Vercel + Render + Supabase) | Complete | Verified live URLs; `docs/screenshots/` |
| Complete documentation & walkthrough prep | Complete | `README.md`, `ARCHITECTURE.md`, `TASKS.md`, `AI_USAGE_LOG.md`, `PROJECT_WALKTHROUGH.md`, `DEMO_SCRIPT.md`, `SUBMISSION.md` |

---

## 6. Genuine Screenshots (`docs/screenshots/`)

- [desktop-genie-chat.png](docs/screenshots/desktop-genie-chat.png) — Desktop 3-panel layout with live MCP Tool Activity, restaurant cards, per-request budget (`₹300`), and cart sidebar.
- [mobile-auth.png](docs/screenshots/mobile-auth.png) — Mobile authentication and onboarding screen.
- [mobile-orders-tracking.png](docs/screenshots/mobile-orders-tracking.png) — Mobile `My Orders` view showing simulated live tracking (`PLACED` -> `ACCEPTED`) and cancellation control.

---

## 7. Known Limitations

- **Simulated Domain:** Restaurant catalog, pricing (`DELIVERY_FEE_INR = 0`, `TAX_INR = 0`), and delivery lifecycle transitions are simulated.
- **Render Free Tier Cold Starts:** After ~15 minutes of inactivity, the Render backend may take 30–50 seconds to wake up on the first request.
- **In-Memory Eval Rate Limiter:** `_eval_rate_buckets` in `backend/app/api/auth.py` is per-process in memory.
- **Browser Voice Support:** Web Speech API (`useVoice.ts`) works best in Chromium browsers; unsupported browsers fall back to text input.
- **Official Eval Edge Cases:** 2 of 40 intents in `evals/latest_eval_report.json` failed due to model/catalog edge cases (0 safety violations).

---

## 8. Manual Submission Steps Remaining

1. **Optional Demo Video:** Record a short 3–5 minute walkthrough video using [DEMO_SCRIPT.md](DEMO_SCRIPT.md) if the challenge submission portal asks for a video link.
2. **Submit the Challenge Form:** Enter the live URLs from Section 1 (`Frontend`, `Backend`, `MCP`, `GitHub`) into the official challenge submission portal and verify all fields before clicking submit.
