"""SQLAlchemy engine and session management for Supabase PostgreSQL (Psycopg 3).

No tables are created or seeded here. This module only provides safe URL
normalization, pooled engine creation, FastAPI session dependency injection,
and non-sensitive health/metadata helpers.
"""

from collections.abc import Generator
import re
from urllib.parse import parse_qsl, quote, unquote, urlencode

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

_URL_RE = re.compile(
    r"^(?P<scheme>postgres(?:ql)?(?:\+\w+)?)://"
    r"(?P<userinfo>.+)@"
    r"(?P<host>[^/@:?#\s]+)"
    r"(?::(?P<port>\d+))?"
    r"(?P<path>/[^?#]*)?"
    r"(?P<query>\?.*)?$"
)

_PLACEHOLDER_MARKERS = (
    "PROJECT_REF",
    "PASSWORD",
    "POOLER_HOST",
    "YOUR_PROJECT_REF",
    "REPLACE_WITH",
)


def is_placeholder_database_url(raw_url: str) -> bool:
    """Return True if DATABASE_URL is empty or still contains template placeholders."""
    cleaned = raw_url.strip()
    if not cleaned:
        return True
    return any(marker in cleaned for marker in _PLACEHOLDER_MARKERS)


def normalize_database_url(raw_url: str) -> str:
    """Normalize a PostgreSQL URI for SQLAlchemy + Psycopg 3.

    - Converts `postgres://` or `postgresql://` to `postgresql+psycopg://`.
    - Safely URL-encodes special characters in the password (such as `@`, `#`,
      `:`, `/`, `?`, `%`, `&`) without double-encoding already encoded values.
    - Adds `sslmode=require` for Supabase hosts when not already specified.
    - Never logs or includes the raw password in raised error messages.
    """
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("DATABASE_URL is empty.")

    if cleaned.startswith("sqlite"):
        return cleaned

    match = _URL_RE.match(cleaned)
    if not match:
        raise ValueError(
            "DATABASE_URL could not be parsed. Expected format: "
            "postgresql+psycopg://postgres.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require"
        )

    scheme = match.group("scheme")
    if scheme in ("postgres", "postgresql", "postgresql+psycopg2"):
        scheme = "postgresql+psycopg"
    elif scheme != "postgresql+psycopg":
        raise ValueError(f"Unsupported PostgreSQL driver scheme: {scheme!r}")

    userinfo = match.group("userinfo")
    if ":" not in userinfo:
        raise ValueError("DATABASE_URL must include both username and password.")
    username, password = userinfo.split(":", 1)

    encoded_user = quote(unquote(username), safe=".")
    encoded_password = quote(unquote(password), safe="")

    host = match.group("host")
    port = match.group("port") or "5432"
    path = match.group("path") or "/postgres"

    raw_query = (match.group("query") or "").lstrip("?")
    query_items = dict(parse_qsl(raw_query, keep_blank_values=True))

    if "supabase.com" in host.lower() or "supabase.co" in host.lower():
        query_items.setdefault("sslmode", "require")

    query_string = f"?{urlencode(query_items)}" if query_items else ""
    return f"{scheme}://{encoded_user}:{encoded_password}@{host}:{port}{path}{query_string}"


def describe_database_target(raw_url: str) -> dict[str, str | int | bool | None]:
    """Return non-sensitive connection metadata suitable for logs/reports.

    Never returns username, password, full host identifier, or full URI.
    """
    cleaned = raw_url.strip()
    if is_placeholder_database_url(cleaned):
        return {"configured": False, "reason": "placeholder_or_empty"}

    match = _URL_RE.match(cleaned)
    if not match:
        return {"configured": False, "reason": "invalid_format"}

    host = match.group("host")
    port = int(match.group("port") or 5432)
    path = (match.group("path") or "/postgres").lstrip("/")
    raw_query = (match.group("query") or "").lstrip("?")
    query_items = dict(parse_qsl(raw_query, keep_blank_values=True))
    is_supabase = "supabase.com" in host.lower() or "supabase.co" in host.lower()
    is_pooler = "pooler.supabase.com" in host.lower()
    sslmode = query_items.get("sslmode") or ("require" if is_supabase else None)

    return {
        "configured": True,
        "driver": "postgresql+psycopg",
        "port": port,
        "database": path or "postgres",
        "sslmode": sslmode,
        "uses_supabase_pooler": is_pooler,
        "session_pooler_port_ok": (port == 5432) if is_pooler else None,
        "host_suffix": (
            "pooler.supabase.com" if is_pooler else ("supabase.co" if is_supabase else "custom")
        ),
    }


def create_db_engine(settings: Settings | None = None) -> Engine:
    """Create a configured SQLAlchemy Engine for PostgreSQL with safe timeouts."""
    cfg = settings or get_settings()
    if is_placeholder_database_url(cfg.database_url):
        raise ValueError(
            "DATABASE_URL is not configured yet. Please paste your Supabase "
            "Session pooler URI into the local `.env` file."
        )

    normalized_url = normalize_database_url(cfg.database_url)
    if normalized_url.startswith("sqlite"):
        return create_engine(normalized_url, future=True)

    return create_engine(
        normalized_url,
        future=True,
        pool_pre_ping=True,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        pool_recycle=cfg.db_pool_recycle_seconds,
        pool_timeout=cfg.db_connect_timeout_seconds,
        connect_args={
            "connect_timeout": cfg.db_connect_timeout_seconds,
            # Ensure queries do not hang indefinitely during health checks
            "options": f"-c statement_timeout={cfg.db_connect_timeout_seconds * 1000}",
        },
    )


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Lazily initialize and return the shared SQLAlchemy Engine."""
    global _engine
    if _engine is None:
        _engine = create_db_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Lazily initialize and return the shared SQLAlchemy sessionmaker."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
            future=True,
        )
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy database session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def verify_connection(engine: Engine | None = None) -> int:
    """Execute `SELECT 1` and return the integer result (1 on success)."""
    target_engine = engine or get_engine()
    with target_engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
    return int(result)
