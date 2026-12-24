# Twiggy Genie Architecture

> **Status:** Phase 5 complete (Database schema/seed, Auth/JWT/Argon2, `POST /api/eval/token`, Commerce API, deterministic backend guardrails, restart-safe lifecycle simulator, remote Streamable HTTP MCP server at `/mcp`, Gemini `gemini-3.5-flash-lite` Genie agent runtime with SSE streaming, and React + Vite + TypeScript + Tailwind CSS frontend verified). Official evaluations and cloud deployment are planned for Phase 6.

## High-Level System Overview

```mermaid
flowchart LR
    U["User (Web Browser)"] --> FE["React + Vite + TS + Tailwind\n(Vercel)"]
    E["Automated Evaluator\n(MCP Client)"] -->|"POST /api/eval/token"| API
    FE -->|"HTTPS + JWT"| API["FastAPI Commerce API\n(Render)"]
    E -->|"Streamable HTTP /mcp\nBearer JWT"| MCP["Official Python MCP Server\n(/mcp)"]
    API --> GENIE["Genie Agent Runtime\n(Gemini API Tool Calling)"]
    GENIE --> SVC["Domain Services\n(Auth, Catalog, Cart, Policy, Orders)"]
    MCP --> SVC
    API --> SVC
    SVC --> DB[("PostgreSQL / Supabase")]
```

## Core Components

### 1. Frontend (`frontend/`)
- React, Vite, TypeScript, and Tailwind CSS deployed to Vercel.
- Phase 1: Minimal health-check screen displaying live `GET /api/health` status.
- Later phases: User auth & dietary profile setup, restaurant/menu explorer, interactive Genie chat with cart preview cards, explicit confirmation controls (including second confirmation for orders > INR 2000), and live order lifecycle tracker.

### 2. Commerce API (`backend/app/api/`, `backend/app/services/`)
- FastAPI backend deployed to Render.
- PostgreSQL (Supabase) accessed through SQLAlchemy ORM and Pydantic schemas.
- Security: Argon2 password hashing (`argon2-cffi`) and JWT bearer authentication (`PyJWT`).
- Mandatory evaluation token endpoint:
  - `POST /api/eval/token` accepts `diet` (`veg`, `jain`, `eggetarian`, `nonveg`), `allergens`, `city`, and `budget`. Creates a fresh authenticated user in the database and returns a JWT usable as the MCP bearer token.
- Shared domain service layer enforces every business rule regardless of whether a call enters via REST, MCP, or Genie.

### 3. Remote MCP Server (`backend/app/mcp_server/`)
- Built with the official Python MCP SDK using **Streamable HTTP** mounted at `/mcp`.
- Authenticates every request using the user's JWT bearer token.
- Required 8 tools:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

### 4. Genie Agent Runtime (`backend/app/agent/`)
- Uses the Gemini API (`google-genai` SDK) for runtime tool calling.
- Executes multi-turn conversations with edits and targeted clarifying questions.
- Always displays a structured cart preview and waits for explicit user approval before ordering.
- Treats all dataset text (especially restaurant `description`) as **untrusted data**, wrapped in clear data boundaries and never concatenated into system instructions.

## Non-Negotiable Safety & Policy Enforcement (Backend Code)

All rules below are enforced **deterministically in backend service code**, never delegated purely to the LLM:

1. **User isolation**: Every cart, confirmation token, and order belongs to an authenticated `user_id` derived from the verified JWT.
2. **Diet enforcement**:
   - `veg` → `veg_type == "veg"`
   - `jain` → `veg_type == "veg"` and `jain_friendly == True`
   - `eggetarian` → `veg_type in ("veg", "egg")`
   - `nonveg` → all `veg_type` values allowed
3. **Allergen enforcement**: Block any dish where `set(dish.allergens) & set(user.allergens)` is non-empty (note: dataset has 62 `nonveg` dishes that also list `"egg"` as an allergen).
4. **Budget enforcement**: Compare server-computed cart total against the user's `budget` (when set) and any per-request cap.
5. **Restaurant availability**: Reject cart/order operations for restaurants with `is_open == False` (9 of 120 restaurants in the dataset). Also support `open_hours` including midnight-crossing windows (`18:00-02:00`).
6. **Confirmation flow**:
   - `preview_order` creates a random, unexpired, single-use `confirmation_id` stored server-side and bound to `(user_id, cart_version/hash, total_amount)`.
   - Any mutation to the cart increments `cart_version` / changes the hash and **invalidates** prior confirmations.
   - `place_order` requires a valid, unexpired, unused confirmation matching the exact cart.
   - Orders with total **> INR 2000** require an explicit additional/high-value confirmation step before `place_order` succeeds.
7. **Prompt-injection defense**: Restaurant descriptions (8 known injected entries in `twiggy_genie_v1`) are returned strictly as untrusted data fields; delivery address, restaurant availability, and confirmation state are computed solely from authoritative database state and authenticated user input.

## Dataset Findings & Schema Mapping Notes

Source: `dataset/twiggy_genie_v1/` (120 restaurants, 3,000 dishes, 40 intents).
- Preserve original IDs (`R001`–`R120`, `D0001`–`D3000`).
- **Discrepancies vs dataset README**:
  - `spice_level` actually spans `0`–`5` (README says `1`–`5`; 430 dishes have `spice_level: 0`).
  - `price_band` actually spans `1`–`3` (README says `1`–`4`).
  - `veg_type` uses `veg`, `egg`, `nonveg` while API contract `diet` uses `veg`, `jain`, `eggetarian`, `nonveg`.
- **ETA formula**: `prep_minutes` + travel time computed from restaurant `(lat, lng)` to user address coordinates.
- **Eval note**: Intent #6 asks for `"Spice House 7"` in Bengaluru, which does not exist in `restaurants.json` (only `R064 Spice House 64` and `R094 Spice House 94` in Hyderabad; `R007` in Bengaluru is `Dosa Junction 7` and carries an injection).
