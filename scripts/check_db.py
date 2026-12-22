"""Safe Supabase PostgreSQL connectivity check script.

Executes `SELECT 1` using SQLAlchemy + Psycopg 3 with a 10-second timeout.
Never prints the database password, full connection URI, or JWT secret.
"""

from pathlib import Path
import sys
import time

# Allow running from repository root without installing the backend package
BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import (  # noqa: E402
    create_db_engine,
    describe_database_target,
    is_placeholder_database_url,
    verify_connection,
)


def main() -> int:
    settings = get_settings()
    print("=== Twiggy Genie Database Connection Check ===")
    print("JWT_SECRET_KEY configured:", len(settings.jwt_secret_key) >= 32 and "REPLACE_WITH" not in settings.jwt_secret_key)

    meta = describe_database_target(settings.database_url)
    print("Target metadata (sanitized):", meta)

    if is_placeholder_database_url(settings.database_url):
        print(
            "STATUS: PENDING — DATABASE_URL in .env still has placeholder values or is empty."
        )
        return 2

    if meta.get("configured") and meta.get("uses_supabase_pooler") is False and meta.get("host_suffix") == "supabase.co":
        print(
            "WARNING: Detected direct `supabase.co` host. For IPv4 compatibility, "
            "use the Supabase Session pooler URI (port 5432, `pooler.supabase.com`)."
        )

    engine = None
    start = time.perf_counter()
    try:
        engine = create_db_engine(settings)
        value = verify_connection(engine)
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"SELECT 1 result: {value}")
        print(f"Latency: {elapsed_ms:.1f} ms")
        print("STATUS: OK — Connected securely to PostgreSQL.")
        return 0
    except SQLAlchemyError as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        # Never print raw SQLAlchemy URL or full exception details if they embed credentials
        orig_name = type(exc.orig).__name__ if getattr(exc, "orig", None) else type(exc).__name__
        print(f"STATUS: FAILED ({orig_name}) after {elapsed_ms:.1f} ms")
        print(
            "Hint: Check that you used the Session pooler URI, replaced PASSWORD "
            "accurately, kept sslmode=require, and that your network allows outbound port 5432."
        )
        return 1
    except ValueError as exc:
        print(f"STATUS: INVALID_CONFIG — {exc}")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
