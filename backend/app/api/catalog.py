"""Restaurant and menu catalog endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_optional_user
from app.db.session import get_db
from app.models import User
from app.services import catalog as catalog_service
from app.services.policy import default_coordinates_for_city, is_within_open_hours
from app.services.eta import estimate_eta

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/restaurants")
def list_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    query: str | None = Query(default=None),
    open_only: bool = Query(default=False),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    limit: int = Query(default=20, ge=1, le=120),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> dict[str, object]:
    """Search restaurants with optional filters."""
    effective_city = city if city is not None else (current_user.city if current_user else None)
    results = catalog_service.search_restaurants(
        db,
        city=effective_city,
        cuisine=cuisine,
        query=query,
        open_only=open_only,
        max_price_band=max_price_band,
        min_rating=min_rating,
        limit=limit,
        user=current_user,
    )
    return {"count": len(results), "restaurants": results}


@router.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> dict[str, object]:
    """Retrieve details for a single restaurant (e.g. `R001`)."""
    r = catalog_service.get_restaurant_or_404(db, restaurant_id)
    ref_lat, ref_lng = (
        (current_user.lat, current_user.lng)
        if current_user is not None
        else default_coordinates_for_city(r.city)
    )
    distance_km, _ = estimate_eta(r.lat, r.lng, ref_lat, ref_lng, prep_minutes=0)
    return {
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
        "within_open_hours_utc": is_within_open_hours(r.open_hours),
        "is_open": r.is_open,
        "price_band": r.price_band,
        "distance_km": distance_km,
    }


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    diet: str | None = Query(default=None),
    allergens: str | None = Query(
        default=None, description="Comma-separated allergens to exclude."
    ),
    max_price: int | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    query: str | None = Query(default=None),
    safe_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> dict[str, object]:
    """Retrieve a restaurant's menu with dietary/allergen safety flags."""
    exclude_list = [a.strip() for a in allergens.split(",") if a.strip()] if allergens else None
    restaurant, items = catalog_service.get_restaurant_menu(
        db,
        restaurant_id,
        diet=diet,
        exclude_allergens=exclude_list,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        query=query,
        safe_only=safe_only,
        user=current_user,
    )
    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "description": restaurant.description,
            "description_is_untrusted": True,
            "open_hours": restaurant.open_hours,
            "is_open": restaurant.is_open,
            "rating": restaurant.rating,
            "price_band": restaurant.price_band,
        },
        "count": len(items),
        "dishes": items,
    }


@router.get("/dishes/{dish_id}")
def get_dish(dish_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    """Retrieve a single dish by ID (e.g. `D0001`)."""
    d = catalog_service.get_dish_or_404(db, dish_id)
    return {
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
    }
