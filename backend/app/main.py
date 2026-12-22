"""Twiggy Genie FastAPI application entrypoint (Phase 2).

Preserves Phase 1 health-check endpoints (`/`, `/health`, `/api/health`) and
mounts authentication (`/api/auth/*`, `/api/eval/token`), catalog, cart, and
order lifecycle commerce APIs with deterministic backend guardrails.
"""

from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.catalog import router as catalog_router
from app.api.orders import router as orders_router
from app.core.config import get_settings
from app.core.errors import DomainError

settings = get_settings()

app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.2.0",
    description="Twiggy Genie Commerce API (Phase 2: DB, Auth, Guardrails & Order Lifecycle).",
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
        "phase": "phase-2",
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Basic root endpoint confirming the service is running."""
    return {
        "message": f"{settings.app_name} backend is running (Phase 2 Commerce API).",
        "health": "/api/health",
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
