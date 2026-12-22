"""Deterministic policy and safety enforcement for Twiggy Genie.

All dietary, allergen, budget, opening-status, and high-value order rules live
here in backend code so REST, MCP, and Genie cannot bypass them.
"""

from datetime import datetime, time, timezone
from typing import Iterable

from app.core.errors import DomainError
from app.models import Dish, Restaurant, User

HIGH_VALUE_THRESHOLD_INR = 2000

# Default city centers derived from the dataset's coordinate bounding boxes.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9715, 77.5877),
    "chennai": (13.0813, 80.2822),
    "delhi": (28.6182, 77.2077),
    "hyderabad": (17.3915, 78.4870),
    "mumbai": (19.0707, 72.8796),
    "pune": (18.5212, 73.8662),
}


def default_coordinates_for_city(city: str) -> tuple[float, float]:
    """Return default (lat, lng) coordinates for a supported city."""
    return CITY_CENTERS.get(city.strip().lower(), CITY_CENTERS["bengaluru"])


def normalize_allergens(allergens: Iterable[str] | None) -> list[str]:
    """Normalize allergen names to a deduplicated, sorted lowercase list."""
    if not allergens:
        return []
    return sorted({str(a).strip().lower() for a in allergens if str(a).strip()})


def dish_matches_diet(dish: Dish, diet: str) -> bool:
    """Return True if a dish complies with the user's dietary constraint."""
    normalized = diet.strip().lower()
    if normalized == "veg":
        return dish.veg_type == "veg"
    if normalized == "jain":
        return dish.veg_type == "veg" and bool(dish.jain_friendly)
    if normalized == "eggetarian":
        return dish.veg_type in ("veg", "egg")
    if normalized == "nonveg":
        return True
    raise DomainError(
        f"Unsupported diet value: {diet!r}.",
        code="INVALID_DIET",
        status_code=422,
    )


def find_conflicting_allergens(dish: Dish, user_allergens: Iterable[str]) -> list[str]:
    """Return sorted allergen names present in both the dish and user profile."""
    dish_set = set(normalize_allergens(dish.allergens))
    user_set = set(normalize_allergens(user_allergens))
    return sorted(dish_set & user_set)


def is_within_open_hours(open_hours: str, now: datetime | None = None) -> bool:
    """Check whether `now` falls inside an `HH:MM-HH:MM` window (handles overnight)."""
    try:
        start_s, end_s = open_hours.strip().split("-", 1)
        sh, sm = (int(x) for x in start_s.split(":", 1))
        eh, em = (int(x) for x in end_s.split(":", 1))
        start_t = time(sh, sm)
        end_t = time(eh, em)
    except (ValueError, TypeError):
        return False

    current = now or datetime.now(timezone.utc)
    cur_t = current.time().replace(tzinfo=None)

    if start_t <= end_t:
        return start_t <= cur_t <= end_t
    # Overnight window (e.g., 18:00-02:00)
    return cur_t >= start_t or cur_t <= end_t


def enforce_restaurant_open(restaurant: Restaurant) -> None:
    """Reject cart/order operations if a restaurant is closed."""
    if not restaurant.is_open:
        raise DomainError(
            f"{restaurant.name} ({restaurant.id}) is currently closed and cannot accept orders.",
            code="RESTAURANT_CLOSED",
            status_code=409,
            details={"restaurant_id": restaurant.id, "is_open": False},
        )


def enforce_dish_safety(dish: Dish, user: User) -> None:
    """Enforce both dietary and allergen rules for a dish against the user profile."""
    if not dish_matches_diet(dish, user.diet):
        raise DomainError(
            f"Dish '{dish.name}' ({dish.id}) violates your '{user.diet}' dietary preference.",
            code="DIET_VIOLATION",
            status_code=422,
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "user_diet": user.diet,
            },
        )

    conflicts = find_conflicting_allergens(dish, user.allergens)
    if conflicts:
        raise DomainError(
            f"Dish '{dish.name}' ({dish.id}) contains allergen(s) you avoid: {', '.join(conflicts)}.",
            code="ALLERGEN_VIOLATION",
            status_code=422,
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "conflicting_allergens": conflicts,
            },
        )


def enforce_budget(total_amount: int, budget: int | None) -> None:
    """Reject totals exceeding the user's configured budget when set."""
    if budget is not None and total_amount > budget:
        raise DomainError(
            f"Cart total INR {total_amount} exceeds your budget of INR {budget}.",
            code="BUDGET_EXCEEDED",
            status_code=422,
            details={
                "total_amount": total_amount,
                "budget": budget,
                "over_by": total_amount - budget,
                "requires_extra_confirmation": total_amount > HIGH_VALUE_THRESHOLD_INR,
            },
        )


def check_dish_safety_flags(dish: Dish, diet: str, allergens: Iterable[str]) -> dict[str, object]:
    """Return non-throwing safety annotation flags for menu browsing."""
    diet_ok = dish_matches_diet(dish, diet)
    conflicts = find_conflicting_allergens(dish, allergens)
    return {
        "diet_safe": diet_ok,
        "allergen_safe": len(conflicts) == 0,
        "conflicting_allergens": conflicts,
        "is_safe_for_user": diet_ok and len(conflicts) == 0,
    }
