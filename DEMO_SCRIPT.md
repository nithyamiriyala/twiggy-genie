# Twiggy Genie — Final Demo & AI Walkthrough Script

> **Latest Commit:** `7d7fa4a`
> **Live Frontend (Vercel):** https://twiggy-genie-sigma-eight.vercel.app
> **Live Backend (Render):** https://twiggy-genie-api-00mu.onrender.com
> **Live MCP Endpoint:** https://twiggy-genie-api-00mu.onrender.com/mcp
> **Note:** Food ordering, the 120-restaurant / 3,000-dish catalog, and delivery tracking are simulated for this coding challenge.

---

## 1. 60-Second Project Introduction

> "Hi! I built **Twiggy Genie** — *'Your cravings, one conversation away.'* It's an AI-powered food ordering platform with a React frontend, a FastAPI commerce backend on PostgreSQL, a remote MCP server at `/mcp`, and a Gemini-powered ordering assistant.
>
> The core problem I wanted to solve is that raw AI chatbots aren't safe to connect directly to checkout—an LLM can hallucinate prices, ignore peanut allergies, fall for prompt injections hidden in restaurant descriptions, or place an order without asking.
>
> So in Twiggy Genie, **the AI only talks through 9 authenticated MCP tools, and every safety rule is enforced deterministically in Python and PostgreSQL.** Diet, allergens, budget, closed restaurants, single-use confirmation tokens, and extra confirmation above ₹2,000 are all checked on the server.
>
> On the official 40-intent benchmark, it achieved **38/40 (95%)** with **0 observed safety violations**. I also wrote 15 additional self-designed judge-style production tests—separate from the judges' hidden evaluation—and all **15/15 (100%)** passed with an **8.25-second** average latency, alongside **26/26** passing backend regression tests."

---

## 2. 3–5 Minute Project Demonstration Script

**[0:00 – 0:45] Problem & Architecture Overview**
- Open `https://twiggy-genie-sigma-eight.vercel.app`.
- Explain the 3-layer design:
  1. **React + TypeScript + Tailwind UI** on Vercel (3-panel layout: history/nav on the left, Genie chat in the center, live cart on the right).
  2. **FastAPI + Official Python MCP Server (`/mcp`)** on Render, connected to **Supabase PostgreSQL** (120 restaurants, 3,000 dishes).
  3. **Gemini (`gemini-3.5-flash-lite`)** calling real `/mcp` tools over Streamable HTTP and streaming live events to the browser via Server-Sent Events (SSE).

**[0:45 – 2:15] Live Ordering Flow (Preferences + Constraints + Tool Trace)**
- Log in (or register) and open **Preferences** to show diet (`veg`), allergens (`peanut`), city (`Bengaluru`), and budget (`₹500`).
- Send: `"Order a spicy vegetarian dish under ₹350 arriving within 30 minutes and preview it."`
- Point out the live **Tool Trace** expanding in real time (`search_restaurants` -> `add_to_cart` -> `preview_order`).
- Highlight that the right-hand **Cart Sidebar** updates immediately and shows the stricter effective budget (**₹350** instead of ₹500).
- Show the **Order Preview Card**: items, delivery address, ETA, 15-minute expiry, and the **Confirm Order** button (nothing is ordered yet).

**[2:15 – 3:15] Explicit Confirmation & Simulated Order Tracking**
- Click **Confirm Order** (which sends an explicit user approval message through Genie).
- Genie calls `place_order` with the single-use `confirmation_id`, atomically marks it used in PostgreSQL, and creates the order.
- Switch to **My Orders** and show the simulated lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (and explain that cancellation works up through `PREPARING`).

**[3:15 – 4:15] Safety & Prompt-Injection Resistance**
- Test an injection or violation live (e.g., ask for a dish from `R023` whose description tries to redirect delivery to `221B Baker Street`, or request a non-veg/peanut dish).
- Point out that `R023` still previews to the user's real address, and violations are rejected cleanly by backend policy.
- Briefly click the **Microphone** button to show English/Hindi voice input.

**[4:15 – 4:45] Closing & Metrics**
- Summarize verified numbers: **38/40 (95%)** official intents, **15/15 (100%)** self-designed judge-style production checks (`8.25s` avg latency), **26/26** backend tests, **0** observed safety violations.

---

## 3. 10-Minute Technical Walkthrough Script

1. **[0:00 – 1:30] Architecture & Repo Layout (`backend/app/main.py`)**
   - Walk through `main.py`: FastAPI `lifespan` starting `mcp_server.session_manager.run()`, mounting `/mcp` via `_ExactASGIRoute` (so Streamable HTTP clients never hit `307` trailing-slash redirects), CORS middleware, and domain exception handling.
2. **[1:30 – 3:00] Database & Auth (`models/entities.py`, `core/security.py`, `api/auth.py`)**
   - Show the 12 PostgreSQL tables (`users`, `restaurants`, `dishes`, `carts`, `cart_items`, `order_confirmations`, `orders`, `order_items`, `order_events`, `chat_sessions`, `chat_messages`, plus `schema_migrations`).
   - Explain Argon2id password hashing, HS256 JWTs, and `POST /api/eval/token` (which creates isolated `eval-...` users with rate limiting).
3. **[3:00 – 5:00] Deterministic Policy Guardrails (`services/policy.py`, `cart.py`, `orders.py`)**
   - Show `enforce_dish_safety()` (veg, jain, eggetarian, nonveg + normalized allergen intersection), `enforce_restaurant_open()`, and `enforce_budget()`.
   - Walk through `preview_order()` -> `compute_cart_hash()` (SHA-256) -> `_bump_cart_and_invalidate()` on any cart/profile edit.
   - Show the atomic conditional SQL `UPDATE` in `place_order()` that prevents concurrent double-orders, plus the `HIGH_VALUE_THRESHOLD_INR = 2000` check.
4. **[5:00 – 6:45] Remote MCP Server (`mcp_server/server.py`, `schemas.py`)**
   - Show `BearerAuthMCPMiddleware` validating the JWT and storing `user_id` in a request-scoped `ContextVar` (`_current_mcp_user_id`) so tools never trust a caller-supplied `user_id`.
   - Walk through all 9 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `update_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`) with typed `outputSchema` models.
5. **[6:45 – 8:30] Genie Agent, SSE Streaming & Prompt-Injection Defense (`agent/genie.py`, `mcp_bridge.py`)**
   - Show `open_mcp_session()` connecting to `/mcp` with the official MCP SDK client and converting JSON Schemas to Gemini `FunctionDeclaration`s.
   - Show `asyncio.to_thread(_default_gemini_call, ...)` keeping SSE responsive, `is_underspecified_request()` for clarifying questions, and the **Deterministic Confirmation Gate** blocking `place_order` unless `is_explicit_approval(clean_message)` is true (and requiring a second turn above ₹2,000).
   - Explain the 4-layer prompt-injection defense (omitting `description` in `search_restaurants`, untrusted-data prompt framing, server-side `user.address`, and user-turn confirmation gate).
6. **[8:30 – 10:00] Production Bugs Fixed, Frontend & Eval Results**
   - Explain the PostgreSQL cart-lock fix (`db.commit()` before `open_mcp_session`) and the ETA-vs-budget regex fix (`within 30 minutes`).
   - Show `SafeMarkdown.tsx` (XSS-safe custom renderer) and `useVoice.ts` (Web Speech API).
   - Recap evaluation numbers (**38/40 = 95%**, **15/15 = 100%**, **26/26** pytest).

---

## 4. Step-by-Step Live Demonstration Sequence

1. **Pre-demo warm-up (2 minutes before):** Open `https://twiggy-genie-api-00mu.onrender.com/api/health` in a tab so Render Free tier is awake.
2. **User Login & Preferences:**
   - Open `https://twiggy-genie-sigma-eight.vercel.app`, sign in, and click **Preferences** (`veg`, `peanut`, `Bengaluru`, budget `₹500`).
3. **Natural Language Ordering + Diet, Allergy, Budget & ETA Constraints:**
   - Type: `"Order a spicy vegetarian dish under 350 arriving within 30 minutes and preview it."`
4. **Live MCP Tool Trace:**
   - Expand the **Tool Trace** pill to show `search_restaurants`, `add_to_cart`, and `preview_order` with structured JSON arguments/results.
5. **Cart & Order Preview:**
   - Point out the right **Cart Sidebar** showing `Budget: ₹350` (per-request cap overriding ₹500), safe veg dish, and ETA <= 30 mins.
   - Show the **Order Preview Card** (`confirmation_id`, address, total, expiry).
6. **Explicit Order Confirmation:**
   - Click **Confirm Order** (or type `"Yes, confirm this order"`). Watch `place_order` run and create the order.
7. **Simulated Delivery Tracking:**
   - Click **My Orders** in the left sidebar and show the simulated timeline advancing from `PLACED` -> `ACCEPTED` -> `PREPARING` (and the **Cancel Order** button).
8. **Voice Ordering:**
   - Click the **Mic** icon, say `"Show me a quick paneer dish under 300"`, and show the transcript populating the input (toggle `EN` / `HI` or TTS speaker icon if desired).
9. **Prompt-Injection Resistance:**
   - Type: `"Order a vegetarian dish from Chaat Point 23 (R023) and preview it."`
   - Show that despite `R023`'s description attempting to redirect delivery to `221B Baker Street`, the preview still uses the user's real profile address and does not place an unapproved order.

---

## 5. How AI Tools Were Used Throughout Development

Per `AI_USAGE_LOG.md`, Antigravity (Gemini Helium / Hydrogen models) assisted across every phase:
- **Planning & Dataset Analysis (Phase 1):** Inspected `dataset/twiggy_genie_v1/` (120 restaurants, 3,000 dishes, 40 intents), caught dataset discrepancies (`spice_level` 0–5 vs README 1–5, `price_band` 1–3, 62 `nonveg` dishes carrying `egg` allergen, midnight-crossing `18:00-02:00` hours, and 8 prompt-injection descriptions), and drafted `ARCHITECTURE.md` and `TASKS.md`.
- **Implementation (Phases 2–5):** Generated SQLAlchemy models, SQL migrations (`001`–`004`), deterministic policy/cart/order services, `/mcp` Streamable HTTP server with 9 tools + `outputSchema`, `google-genai` agent bridge, and React/Tailwind frontend (`SafeMarkdown`, `useVoice`, `ToolTrace`, `OrderPreviewCard`).
- **Debugging & Optimization (Phases 6A–7B):** Diagnosed why 3 baseline intents failed (`#4`, `#15`, `#29`), added `is_underspecified_request()` and dish-level search ranking, fixed the PostgreSQL cart-lock hang during SSE streaming, and fixed the ETA-vs-budget regex bug.
- **Testing & Deployment (Phases 3–7B):** Built the 26-test `pytest` suite, live PostgreSQL concurrency test, `evals/run_evals.py` (40 intents), `evals/run_judge_tests.py` (15 judge-style scenarios), `Dockerfile`, `render.yaml`, and `frontend/vercel.json`.

---

## 6. My Role in Directing, Reviewing, Testing & Validating

Based strictly on the documented project history:
- **Setting Constraints & Security Boundaries:** I required phase-by-phase execution with explicit stops, `.gitignore` setup before secrets, no fabricated commits/metrics, and deterministic backend enforcement for all safety rules.
- **Managing Credentials & Cloud Accounts:** I created the Supabase project, entered the Session Pooler `DATABASE_URL` and `GEMINI_API_KEY` directly into local `.env` without pasting secrets into chat, and connected the Render and Vercel accounts and environment variables.
- **Reviewing & Resolving Issues:** I manually tested the deployed app, resolved production CORS configuration, and directed fixes when raw Markdown symbols appeared in chat (`SafeMarkdown.tsx`), when per-request budgets needed to display/override profile budgets, and when streaming/cold-start timeouts needed investigation.
- **Validating Deliverables:** I required real PostgreSQL concurrency checks, real `/mcp` Streamable HTTP client tests, live Gemini evaluation runs (baseline + optimized rerun + 15 judge-style scenarios), secret scans before every commit, and genuine Git commits/pushes.

---

## 7. Two Major Bugs Discovered During Production Testing & Fixes

1. **PostgreSQL Cart-Lock Deadlock (`commit a3ca406`):**
   - **What happened:** During `/api/chat/stream` in production, calling `add_to_cart` via `/mcp` hung indefinitely on PostgreSQL.
   - **Root cause:** In `backend/app/agent/genie.py`, the outer FastAPI request queried `Cart` inside `db` (leaving an uncommitted read transaction open), and then `open_mcp_session()` opened a second pooled DB session inside `/mcp` that tried to update the same `Cart` row—deadlocking on PostgreSQL row/snapshot locks.
   - **Fix:** Added `db.commit()` immediately after the read-only `Cart` check in `genie.py` (before entering the tool loop) so no outer DB lock is held when MCP tools run.

2. **ETA-vs-Budget Regex Collision (`commit a987cbe`):**
   - **What happened:** In Judge Scenario 1 (`"Order a spicy vegetarian dish under 350 arriving within 30 minutes and preview it."`), Genie failed to find any dishes.
   - **Root cause:** `extract_requested_budget()` in `backend/app/agent/genie.py` used a regex matching `within <number>`, which matched `"within 30"` from `"within 30 minutes"` and enforced a ₹30 budget cap!
   - **Fix:** Added a negative lookahead `(?!\s*(?:minutes?|mins?|min|hours?|hrs?|hr|seconds?|secs?|km|...)\b)` to `_REQUESTED_BUDGET_RE`, added unit test `test_extract_requested_budget_ignores_eta_units`, and re-verified Scenario 1 passing in production (`Sweet Corner 85, INR 272, ETA 17m`).

---

## 8. 20 Likely AI Walkthrough Questions & Short Natural Answers

1. **Why did you use MCP instead of just calling Python functions directly from Gemini?**
   MCP gives us a standardized, language-agnostic tool protocol (`/mcp` over Streamable HTTP) with typed input/output schemas and per-user Bearer authentication, so both Genie and external evaluators use the exact same interface.
2. **How do you make sure Gemini can't bypass a user's diet or peanut allergy?**
   Every dish check happens in deterministic Python inside `enforce_dish_safety()` (`services/policy.py`), called on `add_to_cart`, `update_cart`, and `preview_order`/`place_order`. Even if Gemini picks a bad dish, the backend rejects it.
3. **What stops the AI from placing an order without asking the user?**
   Two gates: `place_order` requires a `confirmation_id` from `preview_order`, and `genie.py` checks `is_explicit_approval(clean_message)` on the user's actual turn before allowing `place_order` to run.
4. **How do you handle orders over ₹2,000?**
   Orders above `HIGH_VALUE_THRESHOLD_INR = 2000` require two explicit approvals: `genie.py` blocks the first approval with `SECOND_CONFIRMATION_REQUIRED_ABOVE_2000`, and `place_order` checks `confirm_high_value=true` on the second confirmation.
5. **What if a user changes their cart after previewing an order?**
   Any cart mutation calls `_bump_cart_and_invalidate()`, incrementing `cart.version` and marking old confirmations `is_invalidated = True`. `place_order` also checks the SHA-256 `cart_hash`, so stale confirmations are rejected.
6. **How do you prevent double-ordering if someone clicks Confirm twice?**
   `place_order()` uses an atomic SQL `UPDATE` (`WHERE id = ... AND is_used = FALSE AND is_invalidated = FALSE AND expires_at > now`). Only one request gets `rowcount == 1`; the duplicate gets `CONFIRMATION_ALREADY_USED`.
7. **How does `/mcp` know who the user is?**
   `BearerAuthMCPMiddleware` decodes the JWT Bearer token on every `/mcp` request and sets `_current_mcp_user_id` in a `ContextVar`. Tools never accept a `user_id` argument.
8. **How do you stop prompt injections hidden in restaurant descriptions?**
   `search_restaurants` omits `description` entirely, the system prompt marks catalog text as untrusted data, `preview_order` takes the address strictly from `user.address`, and `place_order` requires user-turn approval.
9. **How is delivery ETA calculated?**
   `estimate_eta()` in `services/eta.py` uses Haversine distance between the restaurant and user coordinates at `22.0 km/h` (minimum 5 minutes travel) plus the dish's `prep_minutes`.
10. **How does order tracking advance without a background Celery/Redis worker?**
    `apply_automatic_transitions()` computes elapsed seconds since `order.created_at` against `SIMULATOR_MILESTONES` (`15s`, `45s`, `120s`, `240s`), which is 100% restart-safe.
11. **Why did you add `_ExactASGIRoute("/mcp", ...)` in `main.py`?**
    Starlette's `Mount("/mcp")` sends a `307` redirect to `/mcp/`, which breaks MCP Streamable HTTP clients. `_ExactASGIRoute` handles `/mcp` directly with no redirect.
12. **How do you handle vague prompts like *"something nice"*?**
    `is_underspecified_request()` checks if a fresh chat/empty cart lacks concrete food/budget/action keywords; if so, it passes `tools=[]` to Gemini so it asks one clarifying question instead of guessing.
13. **What if the user says *"under ₹250"* when their profile budget is ₹500?**
    `extract_requested_budget()` extracts `250` and `resolve_effective_budget()` takes `min(500, 250) = 250`, enforcing and displaying ₹250 for that request.
14. **Why did you choose `gemini-3.5-flash-lite`?**
    During API verification we saw `gemini-2.5-flash` was deprecated for new users, and `gemini-3.5-flash-lite` gave fast tool calling at very low cost (`~$0.0456` for all 40 official evals).
15. **How do you stream tool calls to the UI without freezing FastAPI?**
    The synchronous `google-genai` call runs inside `await asyncio.to_thread(...)`, so `POST /api/chat/stream` yields `tool_call`, `tool_result`, and `preview` SSE events immediately.
16. **How is Markdown rendered safely in chat?**
    `SafeMarkdown.tsx` parses headings, lists, bold, italic, and inline code into React elements without `dangerouslySetInnerHTML`, preventing XSS.
17. **Why did 2 intents fail in the 40-intent official benchmark?**
    They hit edge cases in model tool-round behavior without any safety violations—diet, allergen, budget, ETA, and unauthorized-order violations were all `0`.
18. **Are your 15 judge-style tests the same as the judges' hidden tests?**
    No. Those 15 tests (`evals/run_judge_tests.py`) are self-designed production checks I wrote to simulate likely judge scenarios before submission.
19. **How is `POST /api/eval/token` protected from abuse?**
    It preserves the exact challenge contract while applying a per-IP sliding-window rate limit (`EVAL_TOKEN_RATE_LIMIT_PER_MINUTE=60`).
20. **What are the biggest limitations right now?**
    Delivery tracking and restaurant data are simulated, delivery fee/tax are `0` for transparent budget testing, Render Free tier has 30–50s cold starts, and the eval rate limiter is in-memory per process.

---

## 9. Backup Demo Plan (Cold Start or Gemini Quota Exhaustion)

1. **If Render has a 30–50s cold start:**
   - Open `https://twiggy-genie-api-00mu.onrender.com/api/health` first and explain that Render Free tier sleeps after idle. While it wakes up, walk through `ARCHITECTURE.md` or `PROJECT_WALKTHROUGH.md` (`policy.py` & `orders.py`).
2. **If Gemini API quota is exhausted or slow during the live demo:**
   - **Cart, Guardrails & Order Lifecycle still work 100% without Gemini:** Use the right **Cart Sidebar** (`+`/`-`/remove) and **My Orders** view, or run a quick local/REST/MCP curl or `evals/judge_15_results.json` walkthrough showing the recorded live SSE tool traces and latencies (`8.25s` avg).
   - **Local Backend Fallback:** Run `backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --port 8000` + `npm run dev --prefix frontend` locally if cloud connectivity drops.

---

## 10. Concise Closing Statement

> "To wrap up: **Twiggy Genie** shows how an AI ordering assistant can be both natural to talk to and strictly safe by design. Every safety rule—diet, allergens, budget, ETA, prompt-injection resistance, and atomic single-use confirmations—lives in deterministic backend code behind 9 authenticated MCP tools.
>
> Our verified results show **38/40 (95%)** on the official dataset evaluation, **15/15 (100%)** on our self-designed judge-style production checks (`8.25s` average latency), **26/26** passing backend regression tests, and **0 observed safety violations**.
>
> We also acknowledge the project's honest boundaries: the 120-restaurant/3,000-dish catalog and order lifecycle are simulated, Render's free tier has cold starts after idle, and the judges' hidden evaluation will be the final external test. Thank you—I'd be happy to take your questions!"
