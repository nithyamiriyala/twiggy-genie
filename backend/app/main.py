"""Minimal Phase 1 FastAPI entrypoint for Twiggy Genie.

Only health-check endpoints are implemented in Phase 1.
Commerce API, /api/eval/token, /mcp Streamable HTTP server, and Genie runtime
will be added in later phases after Phase 1 approval.
"""

from datetime import datetime, timezone
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

APP_NAME = os.getenv("APP_NAME", "Twiggy Genie")
APP_ENV = os.getenv("APP_ENV", "development")

raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app = FastAPI(
    title=f"{APP_NAME} API",
    version="0.1.0",
    description="Phase 1 scaffold for Twiggy Genie commerce API and MCP platform.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _health_payload() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "twiggy-genie-backend",
        "phase": "phase-1",
        "environment": APP_ENV,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Basic root endpoint confirming the service is running."""
    return {
        "message": f"{APP_NAME} backend is running (Phase 1 scaffold).",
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
