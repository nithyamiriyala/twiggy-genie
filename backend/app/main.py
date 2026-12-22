"""Twiggy Genie FastAPI application entrypoint (Phase 3).

Mounts:
- Health checks: `/`, `/health`, `/api/health`
- Auth & Eval: `/api/auth/*`, `/api/eval/token`
- Commerce API: `/api/restaurants*`, `/api/dishes*`, `/api/cart*`, `/api/orders*`
- Remote MCP Server (Streamable HTTP, Bearer JWT auth): `/mcp`
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.routing import Mount, Route

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.catalog import router as catalog_router
from app.api.chat import router as chat_router
from app.api.orders import router as orders_router
from app.core.config import get_settings
from app.core.errors import DomainError
from app.mcp_server import build_mcp_asgi_app, mcp_server
from app.mcp_server.server import reset_mcp_session_manager

settings = get_settings()
mcp_asgi_app = build_mcp_asgi_app()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage the official MCP Streamable HTTP session manager lifecycle."""
    global mcp_asgi_app
    if mcp_asgi_app is not None:
        # Ensure clean restart if the ASGI app lifespan is entered multiple times (e.g., pytest)
        reset_mcp_session_manager()
        mcp_asgi_app = build_mcp_asgi_app()
        for route in _app.router.routes:
            if isinstance(route, _ExactASGIRoute) and route.path == "/mcp":
                route._asgi_app = mcp_asgi_app
            elif isinstance(route, Mount) and route.path == "/mcp":
                route.app = mcp_asgi_app
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.3.0",
    description="Twiggy Genie Commerce API & Remote MCP Server (Phase 3).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    """Return structured, consistent error bodies for policy/business violations."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


def _health_payload() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "twiggy-genie-backend",
        "phase": "phase-4",
        "environment": settings.app_env,
        "mcp_endpoint": "/mcp",
        "chat_endpoint": "/api/chat",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Basic root endpoint confirming the service is running."""
    return {
        "message": f"{settings.app_name} backend is running (Phase 3 Commerce API + MCP).",
        "health": "/api/health",
        "mcp": "/mcp",
    }


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Standard health-check endpoint."""
    return _health_payload()


@app.get("/api/health", tags=["health"])
def api_health() -> dict[str, str]:
    """API-prefixed health-check endpoint used by the frontend."""
    return _health_payload()


app.include_router(auth_router)
app.include_router(catalog_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(chat_router)

class _ExactASGIRoute(Route):
    """Route that dispatches directly to a raw ASGI app without 307 slash redirects."""

    def __init__(self, path: str, asgi_app) -> None:
        super().__init__(path, endpoint=asgi_app, methods=["GET", "POST", "DELETE", "OPTIONS"])
        self._asgi_app = asgi_app

    async def handle(self, scope, receive, send) -> None:
        await self._asgi_app(scope, receive, send)


# Mount `/mcp` directly so Streamable HTTP clients hitting `/mcp` get no 307 redirect.
app.router.routes.append(_ExactASGIRoute("/mcp", mcp_asgi_app))
app.router.routes.append(Mount("/mcp", app=mcp_asgi_app))
