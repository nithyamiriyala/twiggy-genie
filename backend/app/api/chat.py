"""Authenticated Genie chat API endpoints (JSON + SSE streaming) with session history."""

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.genie import run_genie_turn_events
from app.core.errors import DomainError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models import ChatSession, User

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)


def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return None


@router.post("")
async def chat(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run a single multi-turn Genie turn and return reply + tool events."""
    bearer = _extract_bearer(request)
    tool_events: list[dict[str, Any]] = []
    final_payload: dict[str, Any] = {}

    async for ev in run_genie_turn_events(
        db,
        current_user,
        message=payload.message,
        session_id=payload.session_id,
        bearer_token=bearer,
    ):
        if ev["event"] == "tool_result":
            tool_events.append(ev["data"])
        elif ev["event"] == "message":
            final_payload = dict(ev["data"])

    final_payload["tool_events"] = tool_events
    return final_payload


@router.post("/stream")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream Genie progress (tool calls, tool results, previews, reply) via SSE."""
    bearer = _extract_bearer(request)

    async def event_generator():
        try:
            async for ev in run_genie_turn_events(
                db,
                current_user,
                message=payload.message,
                session_id=payload.session_id,
                bearer_token=bearer,
            ):
                yield f"event: {ev['event']}\ndata: {json.dumps(ev['data'])}\n\n"
        except DomainError as exc:
            err = {"code": exc.code, "message": exc.message, "details": exc.details}
            yield f"event: error\ndata: {json.dumps(err)}\n\n"
        except Exception as exc:  # pragma: no cover
            err = {"code": "AGENT_ERROR", "message": str(exc)}
            yield f"event: error\ndata: {json.dumps(err)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/sessions")
def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List chat sessions owned by the authenticated user."""
    rows = db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
    ).scalars().all()
    return {
        "count": len(rows),
        "sessions": [
            {
                "id": s.id,
                "title": s.title,
                "pending_confirmation_id": s.pending_confirmation_id,
                "requires_extra_confirmation": s.requires_extra_confirmation,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
            }
            for s in rows
        ],
    }


@router.get("/sessions/{session_id}")
def get_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve a single chat session and its messages (user-isolated)."""
    session = db.get(ChatSession, session_id.strip())
    if session is None or session.user_id != current_user.id:
        raise DomainError("Chat session not found.", code="SESSION_NOT_FOUND", status_code=404)
    return {
        "id": session.id,
        "title": session.title,
        "pending_confirmation_id": session.pending_confirmation_id,
        "requires_extra_confirmation": session.requires_extra_confirmation,
        "extra_confirmation_granted": session.extra_confirmation_granted,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_events": m.tool_events,
                "preview_data": m.preview_data,
                "order_data": m.order_data,
                "token_usage": m.token_usage,
                "created_at": m.created_at.isoformat(),
            }
            for m in session.messages
        ],
    }
