"""Lightweight versioned SQL migration runner tracked in `schema_migrations`.

Applies numbered `.sql` files in `backend/app/db/migrations/` for PostgreSQL.
For SQLite test engines, creates tables directly via SQLAlchemy metadata so
unit/integration tests stay fast and isolated without needing Alembic.
"""

from pathlib import Path

from sqlalchemy import Engine, text

from app.db.base import Base
import app.models  # noqa: F401 — ensure all ORM models register on Base.metadata

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _ensure_tracking_table(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(128) PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
        )


def run_migrations(engine: Engine) -> list[str]:
    """Apply pending migrations idempotently and return newly applied versions."""
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
        return ["sqlite_metadata_create_all"]

    _ensure_tracking_table(engine)
    sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    applied: list[str] = []

    with engine.connect() as conn:
        existing = {
            row[0]
            for row in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        }

    for sql_file in sql_files:
        version = sql_file.stem
        if version in existing:
            continue
        sql = sql_file.read_text(encoding="utf-8")
        with engine.begin() as conn:
            # Execute the full migration script cleanly within a transaction
            raw_conn = conn.connection
            with raw_conn.cursor() as cur:
                cur.execute(sql)
            conn.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": version},
            )
        applied.append(version)

    return applied
