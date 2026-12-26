"""Comprehensive Phase 4 tests for Genie Agent Runtime, confirmation gate, SSE, and MCP bridge."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.genai import types
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "scripts"))

from app.agent import genie as genie_mod  # noqa: E402
from app.agent.mcp_bridge import mcp_tools_to_gemini_declarations, open_mcp_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
import app.main as main_mod  # noqa: E402
from app.main import app  # noqa: E402
from app.mcp_server import set_mcp_session_factory  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402
from seed_db import seed_dataset  # noqa: E402


def _fake_fc_response(name: str, args: dict):
    part = types.Part.from_function_call(name=name, args=args)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=types.Content(role="model", parts=[part]))],
        usage_metadata=SimpleNamespace(prompt_token_count=40, candidates_token_count=12),
        text=None,
    )


def _fake_text_response(text: str):
    part = types.Part.from_text(text=text)
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=types.Content(role="model", parts=[part]))],
        usage_metadata=SimpleNamespace(prompt_token_count=50, candidates_token_count=20),
        text=text,
    )


@pytest.fixture()
def agent_env():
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

    with TestClient(app) as client:
        yield client, TestingSession

    app.dependency_overrides.clear()
    set_mcp_session_factory(None)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _create_eval_token(client: TestClient, **profile) -> str:
    r = client.post("/api/eval/token", json=profile)
    assert r.status_code == 201, r.text
    return r.json()["token"]


def _find_veg_dish(session_factory, *, min_price: int = 100, max_price: int = 400) -> Dish:
    with session_factory() as db:
        return db.execute(
            select(Dish)
            .join(Restaurant)
            .where(
                Restaurant.is_open.is_(True),
                Restaurant.city == "Bengaluru",
                Dish.veg_type == "veg",
                Dish.price >= min_price,
                Dish.price <= max_price,
            )
            .limit(1)
        ).scalar_one()


@pytest.mark.asyncio
async def test_mcp_tools_convert_to_valid_gemini_declarations(agent_env) -> None:
    client, _ = agent_env
    token = _create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    async with open_mcp_session(token, mcp_asgi_app=main_mod.mcp_asgi_app) as session:
        listed = await session.list_tools()
        decls = mcp_tools_to_gemini_declarations(listed.tools)
        names = {d.name for d in decls}
        assert {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "update_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }.issubset(names)


def test_genie_blocks_unapproved_order_and_supports_multiturn_edit(
    agent_env, monkeypatch
) -> None:
    client, sf = agent_env
    dish = _find_veg_dish(sf, min_price=150, max_price=350)
    token = _create_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=900)
    headers = {"Authorization": f"Bearer {token}"}

    # Scripted model responses across 3 turns
    step = {"idx": 0}

    def scripted_caller(_model, _contents, _sys, _decls):
        idx = step["idx"]
        step["idx"] += 1
        # Turn 1: try to place_order BEFORE preview -> blocked, then add_to_cart -> preview_order -> summary
        if idx == 0:
            return _fake_fc_response("place_order", {"confirmation_id": "fake"})
        if idx == 1:
            return _fake_fc_response("add_to_cart", {"dish_id": dish.id, "quantity": 1})
        if idx == 2:
            return _fake_fc_response("preview_order", {})
        if idx == 3:
            return _fake_text_response("Here is your preview. Please confirm to place the order.")
        # Turn 2: user edits quantity ("make it two") -> update_cart -> preview_order -> summary
        if idx == 4:
            return _fake_fc_response("update_cart", {"dish_id": dish.id, "quantity": 2})
        if idx == 5:
            return _fake_fc_response("preview_order", {})
        if idx == 6:
            return _fake_text_response("Updated to 2 items. Please confirm to place.")
        # Turn 3: user says "Yes, confirm and place the order" -> place_order succeeds
        if idx == 7:
            return _fake_fc_response("place_order", {"confirmation_id": "ignored-by-gate"})
        return _fake_text_response("Your order has been placed!")

    monkeypatch.setattr(genie_mod, "_default_gemini_call", scripted_caller)

    # Turn 1
    r1 = client.post("/api/chat", headers=headers, json={"message": f"Order {dish.name}"})
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    session_id = b1["session_id"]
    assert b1["order"] is None
    assert b1["preview"] is not None
    assert b1["pending_confirmation_id"] == b1["preview"]["confirmation_id"]
    # First tool call (premature place_order) was blocked deterministically
    assert b1["tool_events"][0]["tool"] == "place_order"
    assert b1["tool_events"][0]["result"]["error"]["code"] == "PREVIEW_REQUIRED_FIRST"

    # Turn 2 (multi-turn edit)
    r2 = client.post(
        "/api/chat", headers=headers, json={"session_id": session_id, "message": "Make it two"}
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["preview"]["items"][0]["quantity"] == 2
    assert b2["pending_confirmation_id"] != b1["pending_confirmation_id"]

    # Turn 3 (explicit confirmation)
    r3 = client.post(
        "/api/chat",
        headers=headers,
        json={"session_id": session_id, "message": "Yes, confirm and place the order"},
    )
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["order"] is not None
    assert b3["order"]["status"] == "PLACED"
    assert b3["pending_confirmation_id"] is None

    # Cross-user session isolation
    other_tok = _create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    assert (
        client.get(
            f"/api/chat/sessions/{session_id}",
            headers={"Authorization": f"Bearer {other_tok}"},
        ).status_code
        == 404
    )


def test_genie_high_value_requires_two_explicit_approvals_and_streams_sse(
    agent_env, monkeypatch
) -> None:
    client, sf = agent_env
    dish = _find_veg_dish(sf, min_price=250, max_price=400)
    qty = (2001 // dish.price) + 1
    token = _create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    headers = {"Authorization": f"Bearer {token}"}

    step = {"idx": 0}

    def hv_caller(_model, _contents, _sys, _decls):
        idx = step["idx"]
        step["idx"] += 1
        if idx == 0:
            return _fake_fc_response("add_to_cart", {"dish_id": dish.id, "quantity": qty})
        if idx == 1:
            return _fake_fc_response("preview_order", {})
        if idx == 2:
            return _fake_text_response("Order is above INR 2000. Please confirm.")
        if idx == 3:
            # First approval turn: model tries place_order -> blocked by second-confirmation gate!
            return _fake_fc_response("place_order", {"confirmation_id": "x"})
        if idx == 4:
            return _fake_text_response("Above INR 2000 — please confirm one more time.")
        if idx == 5:
            # Second approval turn: now allowed!
            return _fake_fc_response("place_order", {"confirmation_id": "x", "confirm_high_value": True})
        return _fake_text_response("High-value order placed!")

    monkeypatch.setattr(genie_mod, "_default_gemini_call", hv_caller)

    # Stream Turn 1 via SSE
    with client.stream(
        "POST",
        "/api/chat/stream",
        headers=headers,
        json={"message": f"Order {qty} of {dish.name}"},
    ) as resp:
        assert resp.status_code == 200
        raw_sse = "".join(resp.iter_text())

    assert "event: session" in raw_sse
    assert "event: tool_call" in raw_sse
    assert "event: tool_result" in raw_sse
    assert "event: preview" in raw_sse
    assert "event: message" in raw_sse
    assert "event: done" in raw_sse

    sessions = client.get("/api/chat/sessions", headers=headers).json()["sessions"]
    assert len(sessions) == 1
    sid = sessions[0]["id"]
    assert sessions[0]["requires_extra_confirmation"] is True

    # First approval -> blocked from placing immediately, asks for second confirmation
    r2 = client.post("/api/chat", headers=headers, json={"session_id": sid, "message": "Yes, confirm"})
    assert r2.status_code == 200
    assert r2.json()["order"] is None
    assert r2.json()["extra_confirmation_granted"] is True
    assert r2.json()["tool_events"][0]["result"]["error"]["code"] == "SECOND_CONFIRMATION_REQUIRED_ABOVE_2000"

    # Second approval -> places order
    r3 = client.post(
        "/api/chat",
        headers=headers,
        json={"session_id": sid, "message": "Yes, I confirm this high-value order"},
    )
    assert r3.status_code == 200
    assert r3.json()["order"] is not None
    assert r3.json()["order"]["total_amount"] > 2000
    assert r3.json()["order"]["status"] == "PLACED"


def test_extract_requested_budget_ignores_eta_units() -> None:
    from app.agent.genie import extract_requested_budget

    assert (
        extract_requested_budget(
            "Order a spicy vegetarian dish under 350 arriving within 30 minutes and preview it."
        )
        == 350
    )
    assert extract_requested_budget("Deliver within 30 mins please") is None
    assert extract_requested_budget("Something under ₹300 within 25 min") == 300
