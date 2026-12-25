"""Application settings loaded from environment variables and root `.env`."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: twiggy-genie/ (parents[3] from backend/app/core/config.py)
ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Typed runtime settings with safe local defaults.

    Sensitive values (DATABASE_URL, JWT_SECRET_KEY, API keys) are loaded from
    the environment or local `.env` file and must never be hardcoded or logged.
    """

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_env: str = "development"
    app_name: str = "Twiggy Genie"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (Supabase PostgreSQL via Session Pooler + Psycopg 3)
    database_url: str = Field(default="")
    db_connect_timeout_seconds: int = Field(default=10, ge=1, le=60)
    db_pool_size: int = Field(default=5, ge=1, le=20)
    db_max_overflow: int = Field(default=5, ge=0, le=20)
    db_pool_recycle_seconds: int = Field(default=300, ge=30)

    # Supabase (optional in this step; reserved for later phases)
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # Authentication (JWT) & Abuse Protection
    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    eval_token_rate_limit_per_minute: int = Field(default=60, ge=1, le=1000)

    # Gemini API (reserved for Phase 4+)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
