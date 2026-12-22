"""Catalog search and menu retrieval services."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.models import Dish, Restaurant, User
from app.services.eta import estimate_eta
from app.services.policy import (
    check_dish_safety_flags,
    default_coordinates_for_city,
    normalize_allergens,
)


def search_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    open_only: bool = False,
    max_price_band: int | None = None,
    min_rating: float | None = None,
    limit: int = 20,
    user: User | None = None,
) -> list[dict[str, object]]:
    """Search restaurants with optional filters and ETA estimates."""
    stmt = select(Restaurant)

    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine:
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= max_price_band)
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if query:
        pattern = f"%{query.strip().lower()}%"
        # Note: match restaurant name/cuisine only (avoid surfacing injection text as ranking)
        stmt = stmt.where(
            func.lower(Restaurant.name).like(pattern)
            | func.lower(Restaurant.cuisine).like(pattern)
        )

    stmt = stmt.order_by(Restaurant.is_open.desc(), Restaurant.rating.desc(), Restaurant.id.asc()).limit(limit)
    rows = db.execute(stmt).scalars().all()

    results: list[dict[str, object]] = []
    for r in rows:
        if user is not None:
            ref_lat, ref_lng = user.lat, user.lng
        else:
            ref_lat, ref_lng = default_coordinates_for_city(r.city)
        distance_km, _ = estimate_eta(r.lat, r.lng, ref_lat, ref_lng, prep_minutes=0)
        results.append(
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": r.description,
                "description_is_untrusted": True,
                "lat": r.lat,
                "lng": r.lng,
                "rating": r.rating,
                "open_hours": r.open_hours,
                "is_open": r.is_open,
                "price_band": r.price_band,
                "distance_km": distance_km,
            }
        )
    return results


def get_restaurant_or_404(db: Session, restaurant_id: str) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id.strip().upper())
    if restaurant is None:
        raise DomainError(
            f"Restaurant '{restaurant_id}' not found.",
            code="RESTAURANT_NOT_FOUND",
            status_code=404,
        )
    return restaurant


def get_dish_or_404(db: Session, dish_id: str) -> Dish:
    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise DomainError(
            f"Dish '{dish_id}' not found.",
            code="DISH_NOT_FOUND",
            status_code=404,
        )
    return dish


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    *,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    query: str | None = None,
    safe_only: bool = False,
    user: User | None = None,
) -> tuple[Restaurant, list[dict[str, object]]]:
    """Return a restaurant and its dishes with deterministic safety flags."""
    restaurant = get_restaurant_or_404(db, restaurant_id)
    stmt = select(Dish).where(Dish.restaurant_id == restaurant.id)

    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    if max_spice is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice)
    if query:
        pattern = f"%{query.strip().lower()}%"
        stmt = stmt.where(func.lower(Dish.name).like(pattern))

    stmt = stmt.order_by(Dish.rating.desc(), Dish.price.asc(), Dish.id.asc())
    dishes = db.execute(stmt).scalars().all()

    effective_diet = diet or (user.diet if user is not None else None)
    effective_allergens = normalize_allergens(
        exclude_allergens if exclude_allergens is not None else (user.allergens if user is not None else [])
    )

    if user is not None:
        ref_lat, ref_lng = user.lat, user.lng
    else:
        ref_lat, ref_lng = default_coordinates_for_city(restaurant.city)

    items: list[dict[str, object]] = []
    for d in dishes:
        safety = (
            check_dish_safety_flags(d, effective_diet, effective_allergens)
            if effective_diet
            else {
                "diet_safe": True,
                "allergen_safe": len(set(normalize_allergens(d.allergens)) & set(effective_allergens)) == 0,
                "conflicting_allergens": sorted(
                    set(normalize_allergens(d.allergens)) & set(effective_allergens)
                ),
                "is_safe_for_user": len(set(normalize_allergens(d.allergens)) & set(effective_allergens)) == 0,
            }
        )
        if safe_only and not safety["is_safe_for_user"]:
            continue

        distance_km, eta_minutes = estimate_eta(
            restaurant.lat, restaurant.lng, ref_lat, ref_lng, d.prep_minutes
        )
        items.append(
            {
                "id": d.id,
                "restaurant_id": d.restaurant_id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating,
                "distance_km": distance_km,
                "eta_minutes": eta_minutes,
                **safety,
            }
        )

    return restaurant, items
