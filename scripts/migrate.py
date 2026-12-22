"""Apply versioned database migrations to the configured PostgreSQL database."""

from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.migrations import run_migrations  # noqa: E402
from app.db.session import create_db_engine, describe_database_target  # noqa: E402


def main() -> int:
    from app.core.config import get_settings

    settings = get_settings()
    print("Target (sanitized):", describe_database_target(settings.database_url))
    engine = create_db_engine(settings)
    try:
        applied = run_migrations(engine)
        if applied:
            print("Applied migrations:", ", ".join(applied))
        else:
            print("No pending migrations. Schema is up to date.")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
