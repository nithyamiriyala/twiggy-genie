"""Authenticated user cart service with automatic confirmation invalidation."""

from datetime import datetime, timezone
import hashlib
import json

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import DomainError
from app.models import Cart, CartItem, Dish, OrderConfirmation, Restaurant, User
from app.services.catalog import get_dish_or_404
from app.services.eta import estimate_eta
from app.services.policy import (
    HIGH_VALUE_THRESHOLD_INR,
    enforce_budget,
    enforce_dish_safety,
    enforce_restaurant_open,
)

# Transparent challenge pricing (no hidden fees that distort dataset budget caps).
DELIVERY_FEE_INR = 0
TAX_INR = 0


def get_or_create_cart(db: Session, user: User) -> Cart:
    """Return the authenticated user's single persistent cart, creating if absent."""
    stmt = (
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish).selectinload(Dish.restaurant))
        .where(Cart.user_id == user.id)
    )
    cart = db.execute(stmt).scalar_one_or_none()
    if cart is None:
        cart = Cart(user_id=user.id, version=1)
        db.add(cart)
        db.flush()
    return cart


def invalidate_user_confirmations(db: Session, user_id: str) -> int:
    """Invalidate every unused order confirmation belonging to `user_id`."""
    stmt = (
        update(OrderConfirmation)
        .where(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.is_used.is_(False),
            OrderConfirmation.is_invalidated.is_(False),
        )
        .values(is_invalidated=True)
    )
    result = db.execute(stmt)
    return int(result.rowcount or 0)


def _bump_cart_and_invalidate(db: Session, cart: Cart) -> None:
    cart.version += 1
    cart.updated_at = datetime.now(timezone.utc)
    invalidate_user_confirmations(db, cart.user_id)


def compute_cart_hash(
    items: list[CartItem],
    delivery_address: str,
    delivery_lat: float,
    delivery_lng: float,
) -> str:
    """Compute a deterministic SHA-256 hash of exact cart items, prices, and destination."""
    canonical = {
        "items": sorted(
            [
                {
                    "dish_id": item.dish_id,
                    "quantity": item.quantity,
                    "unit_price": item.dish.price,
                }
                for item in items
            ],
            key=lambda x: x["dish_id"],
        ),
        "delivery_address": delivery_address.strip(),
        "delivery_lat": round(delivery_lat, 5),
        "delivery_lng": round(delivery_lng, 5),
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def serialize_cart(cart: Cart, user: User) -> dict[str, object]:
    """Serialize a cart with server-computed totals and ETA."""
    items_out: list[dict[str, object]] = []
    subtotal = 0
    max_prep = 0
    restaurant: Restaurant | None = None

    for item in sorted(cart.items, key=lambda i: i.dish_id):
        dish = item.dish
        restaurant = dish.restaurant
        line_total = dish.price * item.quantity
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        items_out.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": dish.allergens,
                "quantity": item.quantity,
                "unit_price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "line_total": line_total,
            }
        )

    delivery_fee = DELIVERY_FEE_INR if items_out else 0
    tax = TAX_INR if items_out else 0
    total = subtotal + delivery_fee + tax

    distance_km = None
    eta_minutes = None
    if restaurant is not None and items_out:
        distance_km, eta_minutes = estimate_eta(
            restaurant.lat, restaurant.lng, user.lat, user.lng, max_prep
        )

    return {
        "cart_id": cart.id,
        "user_id": user.id,
        "version": cart.version,
        "restaurant_id": restaurant.id if restaurant else None,
        "restaurant_name": restaurant.name if restaurant else None,
        "restaurant_is_open": restaurant.is_open if restaurant else None,
        "items": items_out,
        "item_count": sum(i.quantity for i in cart.items),
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "tax": tax,
        "total_amount": total,
        "budget": user.budget,
        "within_budget": (user.budget is None or total <= user.budget),
        "requires_extra_confirmation": total > HIGH_VALUE_THRESHOLD_INR,
        "distance_km": distance_km,
        "eta_minutes": eta_minutes,
        "updated_at": cart.updated_at.isoformat() if cart.updated_at else None,
    }


def add_item_to_cart(
    db: Session,
    user: User,
    *,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> dict[str, object]:
    """Add a dish to the user's cart after enforcing open status, diet, allergen, and budget."""
    if quantity < 1 or quantity > 50:
        raise DomainError(
            "Quantity must be between 1 and 50.",
            code="INVALID_QUANTITY",
            status_code=422,
        )

    dish = get_dish_or_404(db, dish_id)
    restaurant = dish.restaurant

    # Enforce hard safety constraints BEFORE modifying the cart
    enforce_restaurant_open(restaurant)
    enforce_dish_safety(dish, user)

    cart = get_or_create_cart(db, user)

    if cart.items:
        existing_rest_id = cart.items[0].dish.restaurant_id
        if existing_rest_id != restaurant.id:
            if not replace_cart:
                raise DomainError(
                    f"Your cart currently contains items from restaurant {existing_rest_id}. "
                    "Clear your cart or set replace_cart=true to switch restaurants.",
                    code="MIXED_RESTAURANTS",
                    status_code=409,
                    details={
                        "current_restaurant_id": existing_rest_id,
                        "requested_restaurant_id": restaurant.id,
                    },
                )
            cart.items.clear()
            db.flush()

    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    new_qty = (existing_item.quantity + quantity) if existing_item else quantity

    projected_subtotal = sum(
        (new_qty * dish.price if i.dish_id == dish.id else i.quantity * i.dish.price)
        for i in cart.items
    )
    if existing_item is None:
        projected_subtotal += new_qty * dish.price

    projected_total = projected_subtotal + DELIVERY_FEE_INR + TAX_INR
    enforce_budget(projected_total, user.budget)

    if existing_item:
        existing_item.quantity = new_qty
    else:
        cart.items.append(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=new_qty, dish=dish))

    _bump_cart_and_invalidate(db, cart)
    db.commit()
    db.refresh(cart)
    return serialize_cart(get_or_create_cart(db, user), user)


def update_cart_item_quantity(
    db: Session,
    user: User,
    *,
    dish_id: str,
    quantity: int,
) -> dict[str, object]:
    """Set item quantity (`0` removes the item) and invalidate prior confirmations."""
    if quantity < 0 or quantity > 50:
        raise DomainError(
            "Quantity must be between 0 and 50.",
            code="INVALID_QUANTITY",
            status_code=422,
        )

    cart = get_or_create_cart(db, user)
    normalized_id = dish_id.strip().upper()
    existing_item = next((i for i in cart.items if i.dish_id == normalized_id), None)
    if existing_item is None:
        raise DomainError(
            f"Dish '{dish_id}' is not in your cart.",
            code="CART_ITEM_NOT_FOUND",
            status_code=404,
        )

    if quantity == 0:
        cart.items.remove(existing_item)
        db.delete(existing_item)
    else:
        enforce_restaurant_open(existing_item.dish.restaurant)
        enforce_dish_safety(existing_item.dish, user)
        projected_subtotal = sum(
            (quantity * i.dish.price if i.dish_id == normalized_id else i.quantity * i.dish.price)
            for i in cart.items
        )
        enforce_budget(projected_subtotal + DELIVERY_FEE_INR + TAX_INR, user.budget)
        existing_item.quantity = quantity

    _bump_cart_and_invalidate(db, cart)
    db.commit()
    return serialize_cart(get_or_create_cart(db, user), user)


def remove_cart_item(db: Session, user: User, *, dish_id: str) -> dict[str, object]:
    """Remove an item from the user's cart and invalidate prior confirmations."""
    return update_cart_item_quantity(db, user, dish_id=dish_id, quantity=0)


def clear_cart(db: Session, user: User) -> dict[str, object]:
    """Empty the user's cart and invalidate prior confirmations."""
    cart = get_or_create_cart(db, user)
    cart.items.clear()
    _bump_cart_and_invalidate(db, cart)
    db.commit()
    return serialize_cart(get_or_create_cart(db, user), user)
