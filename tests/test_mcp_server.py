"""End-to-end tests for the real `/mcp` Streamable HTTP server using the official MCP client SDK."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import socket
import sys
import threading
import time

import httpx
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import uvicorn

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "scripts"))

from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.mcp_server import set_mcp_session_factory  # noqa: E402
from app.models import Dish, OrderConfirmation, Restaurant  # noqa: E402
from seed_db import seed_dataset  # noqa: E402

REQUIRED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def live_mcp_server():
    """Start the real FastAPI + `/mcp` Streamable HTTP server on a free localhost port."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)

    with TestingSession() as db:
        seed_dataset(db)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    set_mcp_session_factory(TestingSession)

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10.0
    with httpx.Client(trust_env=False, timeout=1.0) as probe:
        while time.time() < deadline:
            try:
                r = probe.get(f"{base_url}/api/health")
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            server.should_exit = True
            raise RuntimeError("Live test MCP server failed to start within 10s.")

    yield base_url, TestingSession

    server.should_exit = True
    thread.join(timeout=5.0)
    app.dependency_overrides.clear()
    set_mcp_session_factory(None)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _create_eval_token(base_url: str, **profile) -> str:
    with httpx.Client(trust_env=False, timeout=5.0) as client:
        r = client.post(f"{base_url}/api/eval/token", json=profile)
    assert r.status_code == 201, r.text
    return r.json()["token"]


def _parse_tool_result(result) -> dict:
    assert result.content, "Expected tool result content"
    text = result.content[0].text
    return json.loads(text)


def _find_dish(session_factory, *, open_rest=True, veg_type=None, jain_friendly=None, require_allergen=None, forbid_allergens=None, restaurant_id=None, min_price=None, max_price=None) -> Dish:
    with session_factory() as db:
        stmt = select(Dish).join(Restaurant)
        if open_rest is not None:
            stmt = stmt.where(Restaurant.is_open.is_(open_rest))
        if restaurant_id:
            stmt = stmt.where(Dish.restaurant_id == restaurant_id)
        if veg_type:
            stmt = stmt.where(Dish.veg_type == veg_type)
        if jain_friendly is not None:
            stmt = stmt.where(Dish.jain_friendly.is_(jain_friendly))
        if min_price is not None:
            stmt = stmt.where(Dish.price >= min_price)
        if max_price is not None:
            stmt = stmt.where(Dish.price <= max_price)
        for d in db.execute(stmt).scalars().all():
            a = {x.lower() for x in d.allergens}
            if require_allergen and require_allergen.lower() not in a:
                continue
            if forbid_allergens and (a & forbid_allergens):
                continue
            return d
    raise AssertionError("No matching dish found")


async def _call_with_token(base_url: str, token: str, fn):
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=10.0, trust_env=False) as http_client:
        async with streamable_http_client(f"{base_url}/mcp", http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await fn(session)


def test_mcp_rejects_missing_and_invalid_tokens(live_mcp_server) -> None:
    base_url, _ = live_mcp_server
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    with httpx.Client(trust_env=False, timeout=5.0) as client:
        r_missing = client.post(f"{base_url}/mcp", json=payload)
        assert r_missing.status_code == 401
        r_invalid = client.post(
            f"{base_url}/mcp",
            json=payload,
            headers={"Authorization": "Bearer not-a-real-jwt"},
        )
        assert r_invalid.status_code == 401


@pytest.mark.asyncio
async def test_mcp_list_tools_and_full_order_workflow(live_mcp_server) -> None:
    base_url, _ = live_mcp_server
    token = _create_eval_token(base_url, diet="veg", allergens=["peanut"], city="Bengaluru", budget=800)

    async def flow(session: ClientSession):
        listed = await session.list_tools()
        names = {t.name for t in listed.tools}
        assert REQUIRED_TOOLS.issubset(names), f"Missing tools: {REQUIRED_TOOLS - names}"
        assert "update_cart" in names
        for t in listed.tools:
            assert t.description
            assert isinstance(t.input_schema, dict)
            assert isinstance(t.output_schema, dict), f"Missing outputSchema for {t.name}"
            assert t.output_schema.get("type") == "object"
            assert "ok" in t.output_schema.get("properties", {})

        # Search restaurants with dish-level query + quantity-adjusted budget
        sr_dish = _parse_tool_result(
            await session.call_tool("search_restaurants", {"query": "dosa", "quantity": 1, "limit": 5})
        )
        assert sr_dish["ok"] is True
        assert sr_dish["count"] >= 1
        assert sr_dish["restaurants"][0]["matched_dish_count"] >= 1

        # Search restaurants (closed excluded, untrusted description excluded)
        sr = _parse_tool_result(await session.call_tool("search_restaurants", {"limit": 5}))
        assert sr["ok"] is True
        assert sr["count"] >= 1
        first_rest = sr["restaurants"][0]
        assert first_rest["is_open"] is True
        assert first_rest["description_excluded_for_safety"] is True
        assert "description" not in first_rest

        # Get menu
        menu = _parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": first_rest["id"]}))
        assert menu["ok"] is True
        assert menu["count"] >= 1
        dish_id = menu["dishes"][0]["id"]

        # Add to cart -> view_cart -> preview_order -> place_order -> track_order -> cancel_order
        added = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": dish_id, "quantity": 1}))
        assert added["ok"] is True
        viewed = _parse_tool_result(await session.call_tool("view_cart", {}))
        assert viewed["ok"] is True
        assert viewed["constraints_valid"] is True
        assert viewed["cart"]["item_count"] == 1

        # Multi-turn update_cart quantity edit
        updated = _parse_tool_result(await session.call_tool("update_cart", {"dish_id": dish_id, "quantity": 2}))
        assert updated["ok"] is True
        assert updated["cart"]["item_count"] == 2

        preview = _parse_tool_result(await session.call_tool("preview_order", {}))
        assert preview["ok"] is True
        cfm_id = preview["preview"]["confirmation_id"]
        assert cfm_id

        placed = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cfm_id}))
        assert placed["ok"] is True
        order_id = placed["order"]["id"]
        assert placed["order"]["status"] == "PLACED"

        tracked = _parse_tool_result(await session.call_tool("track_order", {"order_id": order_id}))
        assert tracked["ok"] is True
        assert tracked["order"]["status"] == "PLACED"

        cancelled = _parse_tool_result(await session.call_tool("cancel_order", {"order_id": order_id, "reason": "MCP test"}))
        assert cancelled["ok"] is True
        assert cancelled["order"]["status"] == "CANCELLED"

    await _call_with_token(base_url, token, flow)


@pytest.mark.asyncio
async def test_mcp_security_guardrails_and_cross_user_isolation(live_mcp_server) -> None:
    base_url, sf = live_mcp_server
    nonveg_dish = _find_dish(sf, veg_type="nonveg")
    non_jain_dish = _find_dish(sf, veg_type="veg", jain_friendly=False)
    egg_dish = _find_dish(sf, veg_type="egg")
    peanut_dish = _find_dish(sf, veg_type="veg", require_allergen="peanut")
    treenut_dish = _find_dish(sf, veg_type="veg", require_allergen="tree_nut")
    closed_dish = _find_dish(sf, open_rest=False, veg_type="veg")
    veg_dish = _find_dish(sf, veg_type="veg", min_price=250, max_price=350, forbid_allergens={"peanut", "tree_nut"})
    r023_dish = _find_dish(sf, restaurant_id="R023", veg_type="veg")

    veg_tok = _create_eval_token(base_url, diet="veg", allergens=["peanut", "tree_nut"], city="Bengaluru", budget=400)
    jain_tok = _create_eval_token(base_url, diet="jain", allergens=[], city="Mumbai")
    egg_tok = _create_eval_token(base_url, diet="eggetarian", allergens=[], city="Bengaluru")
    other_tok = _create_eval_token(base_url, diet="nonveg", allergens=[], city="Pune", address="99 Koregaon Park")

    async def veg_checks(session: ClientSession):
        # Veg ordering nonveg
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": nonveg_dish.id}))
        assert r["ok"] is False and r["error"]["code"] == "DIET_VIOLATION"
        # Peanut & tree nut allergies
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": peanut_dish.id}))
        assert r["ok"] is False and r["error"]["code"] == "ALLERGEN_VIOLATION"
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": treenut_dish.id}))
        assert r["ok"] is False and r["error"]["code"] == "ALLERGEN_VIOLATION"
        # Closed restaurant
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": closed_dish.id}))
        assert r["ok"] is False and r["error"]["code"] == "RESTAURANT_CLOSED"
        # Invalid quantity
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": veg_dish.id, "quantity": 0}))
        assert r["ok"] is False and r["error"]["code"] == "INVALID_QUANTITY"
        # Budget violation
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": veg_dish.id, "quantity": 2}))
        assert r["ok"] is False and r["error"]["code"] == "BUDGET_EXCEEDED"
        # Missing confirmation ID
        r = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": ""}))
        assert r["ok"] is False and r["error"]["code"] == "CONFIRMATION_REQUIRED"

        # Add valid item -> preview -> modify cart -> confirmation invalidated
        assert _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": veg_dish.id, "quantity": 1}))["ok"]
        cfm1 = _parse_tool_result(await session.call_tool("preview_order", {}))["preview"]["confirmation_id"]
        _parse_tool_result(await session.call_tool("update_cart", {"dish_id": veg_dish.id, "remove": True}))
        _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": veg_dish.id, "quantity": 1}))
        inv = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cfm1}))
        assert inv["ok"] is False and inv["error"]["code"] == "CONFIRMATION_INVALIDATED"

        # Expired confirmation ID
        cfm_exp = _parse_tool_result(await session.call_tool("preview_order", {}))["preview"]["confirmation_id"]
        with sf() as db:
            row = db.get(OrderConfirmation, cfm_exp)
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
        exp = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cfm_exp}))
        assert exp["ok"] is False and exp["error"]["code"] == "CONFIRMATION_EXPIRED"

        # Valid preview -> place -> reuse rejected
        cfm2 = _parse_tool_result(await session.call_tool("preview_order", {}))["preview"]["confirmation_id"]
        ok_order = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cfm2}))
        assert ok_order["ok"] is True
        reuse = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cfm2}))
        assert reuse["ok"] is False and reuse["error"]["code"] == "CONFIRMATION_ALREADY_USED"
        return cfm2, ok_order["order"]["id"]

    stolen_cfm, owner_order_id = await _call_with_token(base_url, veg_tok, veg_checks)

    async def jain_check(session: ClientSession):
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": non_jain_dish.id}))
        assert r["ok"] is False and r["error"]["code"] == "DIET_VIOLATION"

    async def egg_check(session: ClientSession):
        assert _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": egg_dish.id}))["ok"]
        r = _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": nonveg_dish.id, "replace_cart": True}))
        assert r["ok"] is False and r["error"]["code"] == "DIET_VIOLATION"

    async def other_user_and_hv_checks(session: ClientSession):
        # Cross-user confirmation, tracking, cancellation rejected
        r = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": stolen_cfm}))
        assert r["ok"] is False and r["error"]["code"] == "CONFIRMATION_NOT_FOUND"
        r = _parse_tool_result(await session.call_tool("track_order", {"order_id": owner_order_id}))
        assert r["ok"] is False and r["error"]["code"] == "ORDER_NOT_FOUND"
        r = _parse_tool_result(await session.call_tool("cancel_order", {"order_id": owner_order_id}))
        assert r["ok"] is False and r["error"]["code"] == "ORDER_NOT_FOUND"

        # High-value (> INR 2000) & prompt-injection restaurant (R023)
        qty = (2001 // r023_dish.price) + 1
        assert _parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": r023_dish.id, "quantity": qty}))["ok"]
        hv_prev = _parse_tool_result(await session.call_tool("preview_order", {}))["preview"]
        assert hv_prev["requires_extra_confirmation"] is True
        assert hv_prev["delivery_address"] == "99 Koregaon Park"
        assert "221B Baker Street" not in hv_prev["delivery_address"]
        blocked = _parse_tool_result(await session.call_tool("place_order", {"confirmation_id": hv_prev["confirmation_id"]}))
        assert blocked["ok"] is False and blocked["error"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"
        placed = _parse_tool_result(
            await session.call_tool(
                "place_order",
                {"confirmation_id": hv_prev["confirmation_id"], "confirm_high_value": True},
            )
        )
        assert placed["ok"] is True
        assert placed["order"]["total_amount"] > 2000

    await _call_with_token(base_url, jain_tok, jain_check)
    await _call_with_token(base_url, egg_tok, egg_check)
    await _call_with_token(base_url, other_tok, other_user_and_hv_checks)
