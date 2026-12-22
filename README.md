# Twiggy Genie

AI-powered food ordering platform built for a 2-day coding challenge, combining a FastAPI commerce API, a remote MCP server (Streamable HTTP at `/mcp`), and a Gemini-powered Genie web agent.

> **Current Status:** **Phase 2 complete (Database, Auth, Guardrails & Commerce API).** Remote MCP server (`/mcp`), Genie agent runtime, full web UI, official 25+ intent evaluation, and deployment are **not implemented yet** (Phases 3–6).

## Honest Feature Status

| Component | Status | Notes |
| --- | --- | --- |
| Dataset inspection (`dataset/twiggy_genie_v1/`) | Done | 120 restaurants, 3,000 dishes, 40 intents inspected; 8 prompt-injection descriptions and README discrepancies documented |
| Project folder structure & Git init | Done | Clean separation for `backend`, `frontend`, `dataset`, `evals`, `tests`, `scripts`; `.gitignore` & `.env.example` (placeholders only) configured |
| Backend health checks (`GET /`, `/health`, `/api/health`) | Verified | Returns `phase: phase-2`; live `uvicorn` returned 200 OK |
| Frontend minimal health check | Built & linted (proxy check pending) | `tsc -b && vite build` succeeded in 221ms; `oxlint` 0 warnings/0 errors; live Vite `/api/health` proxy verification pending |
| Supabase PostgreSQL schema & seed (`001_initial_schema`) | Verified | 10 tables in `public` (`restaurants`: 120, `dishes`: 3,000, `R001`/`D0001` preserved, 9 closed, 768 Jain-friendly); idempotent `scripts/seed_db.py` |
| JWT auth, Argon2 hashing, `POST /api/eval/token` | Verified | Register/login/profile (`GET`/`PATCH /api/auth/me`) + mandatory eval token supporting `veg`, `jain`, `eggetarian`, `nonveg` |
| Commerce API & backend guardrails | Verified | Diet, allergen, budget, closed-restaurant, confirmation ID (single-use/expiry/invalidation), >INR 2000 extra confirmation, user isolation, full lifecycle (`placed`→`delivered`/`cancelled`), untrusted-description protection |
| Automated test suite (`pytest`) | Verified | **19 passed in 10.16s** (10 commerce/security + 6 DB config + 3 health) |
| Remote MCP server (`/mcp`, 8 tools) | Not started | Phase 3 |
| Genie agent runtime (Gemini tool calling) | Not started | Phase 4 |
| Full web UI (browse, Genie chat, cart preview, order tracking) | Not started | Phase 5 |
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

Run Phase 1 backend tests:
```powershell
backend\.venv\Scripts\pytest.exe
```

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
