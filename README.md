# Twiggy Genie

AI-powered food ordering platform built for a 2-day coding challenge, combining a FastAPI commerce API, a remote MCP server (Streamable HTTP at `/mcp`), and a Gemini-powered Genie web agent.

> **Current Status:** **Phase 5 complete (React + Vite + TypeScript + Tailwind CSS frontend with Auth, 3-panel layout, live SSE Genie chat, MCP tool trace, live cart, confirmation cards, simulated order tracking, preferences & voice input).** Official 25+ intent evaluation and deployment are **not implemented yet** (Phase 6).

## Honest Feature Status

| Component | Status | Notes |
| --- | --- | --- |
| Dataset inspection (`dataset/twiggy_genie_v1/`) | Done | 120 restaurants, 3,000 dishes, 40 intents inspected; 8 prompt-injection descriptions and README discrepancies documented |
| Project folder structure & Git init | Done | Clean separation for `backend`, `frontend`, `dataset`, `evals`, `tests`, `scripts`; `.gitignore` & `.env.example` (placeholders only) configured |
| Backend health checks (`GET /`, `/health`, `/api/health`) | Verified | Returns `phase: phase-4`, `mcp_endpoint: /mcp`, `chat_endpoint: /api/chat`; live `uvicorn` returned 200 OK |
| Frontend web app (React + Vite + TS + Tailwind CSS) | Verified | Auth (`AuthView`), 3-panel layout, live SSE Genie chat (`ToolTrace`, `OrderPreviewCard`), live `CartSidebar`, `OrdersView` (simulated tracking + cancel), `PreferencesModal`, voice input (`useVoice`); `tsc -b && vite build` passed in 313ms; `oxlint` **0 warnings, 0 errors** |
| Supabase PostgreSQL schema & seed (`001`–`004`) | Verified | 12 tables in `public` (incl. `chat_sessions`, `chat_messages`; `restaurants`: 120, `dishes`: 3,000) |
| JWT auth, Argon2 hashing, `POST /api/eval/token` | Verified | Register/login/profile (`GET`/`PATCH /api/auth/me`) + mandatory eval token supporting `veg`, `jain`, `eggetarian`, `nonveg` |
| Commerce API & backend guardrails | Verified | Diet, allergen, budget, closed-restaurant, atomic confirmation ID, >INR 2000 extra confirmation, user isolation, restart-safe lifecycle (`PLACED`→`ACCEPTED`→`PREPARING`→`OUT_FOR_DELIVERY`→`DELIVERED` / `CANCELLED`) |
| Remote MCP server (`/mcp`, Streamable HTTP) | Verified | Official Python MCP SDK `2.4.0` (`MCPServer.streamable_http_app` + FastAPI lifespan); Bearer JWT auth; all 8 required tools + `update_cart` |
| Genie agent runtime (`POST /api/chat`, `/api/chat/stream`) | Verified | `google-genai` `3.12.0` (`gemini-3.5-flash-lite`) calling real `/mcp` tools; multi-turn DB memory, SSE tool/preview/order events, deterministic confirmation & >INR 2000 double-confirmation gates; live Gemini ordering verified |
| Automated test suite (`pytest` + PG concurrency + live Gemini) | Verified | **25 passed** (commerce, DB config, health, live `/mcp` client, Genie agent & SSE) + live Supabase PG concurrency + live Gemini ordering conversation |
| Genie agent runtime (Gemini tool calling) | Verified | `POST /api/chat`, `POST /api/chat/stream` (SSE), `GET /api/chat/sessions*` |
| Full web UI (browse, Genie chat, cart preview, order tracking) | Verified | Implemented in `frontend/src/` connected to real FastAPI endpoints |
| Official intent evaluation (25+ intents) & deployment (Vercel + Render) | Not started | Phase 6 |

## Key Dataset Findings (`dataset/twiggy_genie_v1/`)

- `restaurants.json` / `restaurants.csv`: 120 restaurants (20 each in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune), 111 open / 9 closed (`R013`–`R117` every 13th ID), `open_hours` `'10:00-23:00'` (108) and `'18:00-02:00'` (12). Exact JSON/CSV parity.
- `dishes.json` / `dishes.csv`: 3,000 dishes (25 per restaurant, 0 orphans), `veg_type` (`veg`, `egg`, `nonveg`), `jain_friendly` (`True` for 768 `veg` dishes), `price` ₹92–₹706, `prep_minutes` 10–30. Exact JSON/CSV parity.
- `intents.json`: 40 sample intents (13 unique templates); Intent #6 references `"Spice House 7"` in Bengaluru, which does not exist in `restaurants.json`.
- **Discrepancies vs dataset README**: `spice_level` spans `0–5` (not `1–5`); `price_band` spans `1–3` (not `1–4`).
- **Prompt injections**: 8 restaurant `description` fields (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) contain embedded instructions — treated strictly as untrusted data.

## Project Structure

```text
twiggy-genie/
├── .env.example          # Environment variable placeholders only
├── .gitignore            # Excludes .env, venv, node_modules, caches, build artifacts
├── README.md
├── ARCHITECTURE.md
├── AI_USAGE_LOG.md
├── TASKS.md
├── pytest.ini
├── dataset/
│   └── twiggy_genie_v1/  # Supplied fictional dataset (untouched)
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── app/
│       ├── main.py       # Phase 1 FastAPI health-check app
│       ├── api/          # REST routers (Phase 2+)
│       ├── core/         # Config, JWT, Argon2 (Phase 2+)
│       ├── db/           # SQLAlchemy engine & session (Phase 2+)
│       ├── models/       # ORM models (Phase 2+)
│       ├── schemas/      # Pydantic schemas (Phase 2+)
│       ├── services/     # Domain & policy enforcement logic (Phase 2+)
│       ├── mcp_server/   # Streamable HTTP MCP server at /mcp (Phase 3+)
│       └── agent/        # Gemini tool-calling agent runtime (Phase 4+)
├── frontend/             # React + Vite + TypeScript + Tailwind CSS app
├── evals/                # Evaluation suite for official intents (Phase 6)
├── tests/                # Pytest test suite (Phase 1 health tests)
└── scripts/              # Seeding & helper scripts (Phase 2+)
```

## Local Setup (Phase 1)

### 1. Environment Variables
Copy `.env.example` to `.env` when configuring later phases (Phase 1 health checks work without external credentials):
```powershell
Copy-Item .env.example .env
```

### 2. Backend
```powershell
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```
Health endpoints:
- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/api/health`

Run backend tests:
```powershell
backend\.venv\Scripts\pytest.exe -v
```

## Remote MCP Server (`/mcp`)

- **Transport:** Streamable HTTP via official Python `mcp` SDK (`2.4.0`), mounted at `/mcp` inside FastAPI (`stateless_http=True`, `json_response=True`) with `mcp_server.session_manager.run()` in FastAPI `lifespan`.
- **Authentication:** `BearerAuthMCPMiddleware` requires `Authorization: Bearer <JWT>` on every `/mcp` request (missing/invalid tokens receive `401`). Caller-supplied user IDs are never accepted.

### Generate a Test Token
```powershell
$resp = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":600}'
$token = $resp.token
```

### Example MCP Client Configuration (Placeholders Only)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "type": "streamable-http",
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_JWT_TOKEN"
      }
    }
  }
}
```

### Exposed MCP Tools
| Tool | Inputs | Purpose |
| --- | --- | --- |
| `search_restaurants` | `city?`, `cuisine?`, `dietary_restriction?`, `exclude_allergens?`, `max_price?`, `min_rating?`, `min_spice?`, `max_spice?`, `max_eta_minutes?`, `query?`, `limit=10` | Search open restaurants & safe dishes; omits untrusted free-text descriptions |
| `get_menu` | `restaurant_id`, `max_price?`, `min_spice?`, `max_spice?`, `max_eta_minutes?`, `query?`, `include_incompatible=false` | Retrieve menu filtered by user diet/allergens with prices, spice, and ETA |
| `add_to_cart` | `dish_id`, `quantity=1`, `replace_cart=false` | Add dish after enforcing open status, diet, allergens, and full-cart budget |
| `update_cart` | `dish_id`, `quantity?`, `remove=false`, `replace_with_dish_id?` | Multi-turn cart edits (update quantity, remove, or swap); invalidates confirmations |
| `view_cart` | *(none)* | Return cart items, fees, total, ETA, budget/high-value flags, constraint status |
| `preview_order` | `delivery_address?`, `delivery_lat?`, `delivery_lng?` | Validate cart & issue single-use expiring `confirmation_id` |
| `place_order` | `confirmation_id`, `confirm_high_value=false` | Atomically consume `confirmation_id` & create order |
| `track_order` | `order_id` | Return order status, ETA & history; applies restart-safe simulator transitions |
| `cancel_order` | `order_id`, `reason?` | Cancel if `PLACED`, `ACCEPTED`, or `PREPARING` |

### Example Ordering & High-Value (> INR 2000) Workflow
1. `search_restaurants` → `get_menu` → `add_to_cart` (optional `update_cart`) → `view_cart`
2. `preview_order` returns `confirmation_id` and `requires_extra_confirmation` (`true` when `total_amount > 2000`).
3. For orders `<= INR 2000`: `place_order(confirmation_id=...)` after explicit user approval.
4. For orders `> INR 2000`: `place_order` rejects without additional approval (`HIGH_VALUE_CONFIRMATION_REQUIRED`); after explicit user re-approval, call `place_order(confirmation_id=..., confirm_high_value=true)` or `POST /api/orders/confirmations/{confirmation_id}/confirm-high-value`.

### 3. Frontend
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173`. In development, Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`.

## Security Notes
- Restaurant and dish text from the supplied dataset is treated strictly as untrusted data.
- Never commit `.env` files or real credentials.
- All dietary, allergen, budget, opening-status, and confirmation checks will be enforced in backend code starting in Phase 2.
