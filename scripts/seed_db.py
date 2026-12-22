"""Idempotent seed script for `dataset/twiggy_genie_v1/`.

Preserves all original restaurant IDs (`R001`–`R120`) and dish IDs
(`D0001`–`D3000`). Safe to re-run repeatedly without duplicating rows.
"""

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
DATASET_DIR = ROOT_DIR / "dataset" / "twiggy_genie_v1"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.dialects.postgresql import insert as pg_insert  # noqa: E402
from sqlalchemy.dialects.sqlite import insert as sqlite_insert  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.migrations import run_migrations  # noqa: E402
from app.db.session import create_db_engine, describe_database_target  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402


def _upsert_batch(session: Session, model: type, rows: list[dict], chunk_size: int = 500) -> int:
    """Dialect-aware idempotent bulk upsert using primary key `id`."""
    dialect = session.get_bind().dialect.name
    insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
    table = model.__table__

    for i in range(0, len(rows), chunk_size):
        batch = rows[i : i + chunk_size]
        stmt = insert_fn(table).values(batch)
        update_cols = {
            col.name: getattr(stmt.excluded, col.name)
            for col in table.columns
            if col.name != "id"
        }
        stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=update_cols)
        session.execute(stmt)
    return len(rows)


def seed_dataset(session: Session, dataset_dir: Path = DATASET_DIR) -> tuple[int, int]:
    """Load restaurants.json and dishes.json idempotently; return final DB counts."""
    restaurants_path = dataset_dir / "restaurants.json"
    dishes_path = dataset_dir / "dishes.json"

    with restaurants_path.open(encoding="utf-8") as f:
        restaurants = json.load(f)
    with dishes_path.open(encoding="utf-8") as f:
        dishes = json.load(f)

    # Normalize allergen strings to lowercase while preserving original text verbatim.
    rest_rows = [
        {
            "id": str(r["id"]),
            "name": str(r["name"]),
            "city": str(r["city"]),
            "cuisine": str(r["cuisine"]),
            "description": str(r["description"]),
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
            "rating": float(r["rating"]),
            "open_hours": str(r["open_hours"]),
            "is_open": bool(r["is_open"]),
            "price_band": int(r["price_band"]),
        }
        for r in restaurants
    ]

    dish_rows = [
        {
            "id": str(d["id"]),
            "restaurant_id": str(d["restaurant_id"]),
            "name": str(d["name"]),
            "veg_type": str(d["veg_type"]),
            "jain_friendly": bool(d["jain_friendly"]),
            "spice_level": int(d["spice_level"]),
            "allergens": [str(a).strip().lower() for a in d.get("allergens", [])],
            "price": int(d["price"]),
            "prep_minutes": int(d["prep_minutes"]),
            "rating": float(d["rating"]),
        }
        for d in dishes
    ]

    _upsert_batch(session, Restaurant, rest_rows, chunk_size=120)
    _upsert_batch(session, Dish, dish_rows, chunk_size=500)
    session.commit()

    rest_count = session.execute(select(func.count()).select_from(Restaurant)).scalar_one()
    dish_count = session.execute(select(func.count()).select_from(Dish)).scalar_one()
    return int(rest_count), int(dish_count)


def main() -> int:
    from app.core.config import get_settings

    settings = get_settings()
    print("Target (sanitized):", describe_database_target(settings.database_url))
    engine = create_db_engine(settings)
    try:
        applied = run_migrations(engine)
        if applied:
            print("Applied migrations:", ", ".join(applied))
        with Session(engine) as session:
            rest_count, dish_count = seed_dataset(session)
        print(f"Seed complete — restaurants: {rest_count}, dishes: {dish_count}")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
