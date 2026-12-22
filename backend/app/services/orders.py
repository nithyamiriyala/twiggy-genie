"""Order preview, atomic confirmation consumption, placement, tracking, and lifecycle simulator."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import DomainError
from app.models import Order, OrderConfirmation, OrderEvent, OrderItem, User
from app.services.cart import (
    DELIVERY_FEE_INR,
    TAX_INR,
    compute_cart_hash,
    get_or_create_cart,
    invalidate_user_confirmations,
)
from app.services.eta import estimate_eta
from app.services.policy import (
    HIGH_VALUE_THRESHOLD_INR,
    enforce_budget,
    enforce_dish_safety,
    enforce_restaurant_open,
)

CONFIRMATION_TTL_MINUTES = 15

# Assignment lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED | CANCELLED
NEXT_ORDER_STATUS: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}

CANCELLABLE_STATUSES = frozenset({"PLACED", "ACCEPTED", "PREPARING"})

# Restart-safe automatic simulator schedule (elapsed seconds from order.created_at)
SIMULATOR_MILESTONES: tuple[tuple[str, int, str], ...] = (
    ("ACCEPTED", 15, "Restaurant accepted your order."),
    ("PREPARING", 45, "Kitchen is preparing your dishes."),
    ("OUT_FOR_DELIVERY", 120, "Delivery partner picked up your order."),
    ("DELIVERED", 240, "Order delivered."),
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_cart_for_checkout(user: User, cart) -> tuple[object, int, int, int, int]:
    """Re-verify every policy rule across the entire cart before preview or placement."""
    if not cart.items:
        raise DomainError(
            "Your cart is empty. Add items before previewing or placing an order.",
            code="EMPTY_CART",
            status_code=400,
        )

    restaurants = {item.dish.restaurant_id for item in cart.items}
    if len(restaurants) > 1:
        raise DomainError(
            "Cart contains items from multiple restaurants.",
            code="MIXED_RESTAURANTS",
            status_code=409,
        )

    restaurant = cart.items[0].dish.restaurant
    enforce_restaurant_open(restaurant)

    subtotal = 0
    max_prep = 0
    for item in cart.items:
        enforce_dish_safety(item.dish, user)
        subtotal += item.dish.price * item.quantity
        max_prep = max(max_prep, item.dish.prep_minutes)

    delivery_fee = DELIVERY_FEE_INR
    tax = TAX_INR
    total_amount = subtotal + delivery_fee + tax
    enforce_budget(total_amount, user.budget)

    return restaurant, subtotal, delivery_fee, tax, max_prep


def apply_automatic_transitions(
    db: Session,
    order: Order,
    *,
    now: datetime | None = None,
) -> bool:
    """Apply any due lifecycle transitions based on elapsed time since `order.created_at`.

    Restart-safe: relies solely on persisted timestamps, never in-memory timers.
    Never modifies terminal orders (`DELIVERED`, `CANCELLED`).
    """
    if order.status in ("DELIVERED", "CANCELLED"):
        return False

    current_time = _ensure_utc(now or datetime.now(timezone.utc))
    created_at = _ensure_utc(order.created_at)
    elapsed_seconds = (current_time - created_at).total_seconds()
    existing_statuses = {e.status for e in order.events}
    changed = False

    for target_status, after_seconds, note in SIMULATOR_MILESTONES:
        if elapsed_seconds < after_seconds:
            break
        if target_status in existing_statuses:
            continue
        event_time = created_at + timedelta(seconds=after_seconds)
        order.status = target_status
        order.updated_at = event_time
        event = OrderEvent(
            order_id=order.id,
            status=target_status,
            note=note,
            created_at=event_time,
        )
        db.add(event)
        order.events.append(event)
        existing_statuses.add(target_status)
        changed = True

    if changed:
        db.commit()
    return changed


def preview_order(
    db: Session,
    user: User,
    *,
    delivery_address: str | None = None,
    delivery_lat: float | None = None,
    delivery_lng: float | None = None,
) -> dict[str, object]:
    """Create a fresh, single-use confirmation bound to the exact cart, user, profile, and address."""
    cart = get_or_create_cart(db, user)
    restaurant, subtotal, delivery_fee, tax, max_prep = _validate_cart_for_checkout(user, cart)
    total_amount = subtotal + delivery_fee + tax

    # Delivery address comes strictly from the authenticated user or explicit request.
    # Never from restaurant descriptions or untrusted catalog text.
    final_address = (delivery_address or user.address).strip()
    if not final_address:
        raise DomainError("Delivery address cannot be empty.", code="INVALID_ADDRESS", status_code=422)
    final_lat = delivery_lat if delivery_lat is not None else user.lat
    final_lng = delivery_lng if delivery_lng is not None else user.lng

    cart_hash = compute_cart_hash(cart.items, final_address, final_lat, final_lng)
    distance_km, eta_minutes = estimate_eta(
        restaurant.lat, restaurant.lng, final_lat, final_lng, max_prep
    )

    # Invalidate older unused confirmations so only the latest preview is valid
    invalidate_user_confirmations(db, user.id)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
    requires_extra = total_amount > HIGH_VALUE_THRESHOLD_INR

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        cart_version=cart.version,
        cart_hash=cart_hash,
        delivery_address=final_address,
        delivery_lat=final_lat,
        delivery_lng=final_lng,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax=tax,
        total_amount=total_amount,
        requires_extra_confirmation=requires_extra,
        extra_confirmed=False,
        is_used=False,
        is_invalidated=False,
        expires_at=expires_at,
        created_at=now,
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    return {
        "confirmation_id": confirmation.id,
        "expires_at": confirmation.expires_at.isoformat(),
        "cart_version": confirmation.cart_version,
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "items": [
            {
                "dish_id": item.dish.id,
                "dish_name": item.dish.name,
                "quantity": item.quantity,
                "unit_price": item.dish.price,
                "line_total": item.dish.price * item.quantity,
            }
            for item in sorted(cart.items, key=lambda i: i.dish_id)
        ],
        "delivery_address": final_address,
        "delivery_lat": final_lat,
        "delivery_lng": final_lng,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "tax": tax,
        "total_amount": total_amount,
        "distance_km": distance_km,
        "eta_minutes": eta_minutes,
        "requires_extra_confirmation": requires_extra,
        "extra_confirmed": False,
        "message": (
            f"Order total is INR {total_amount} (above INR {HIGH_VALUE_THRESHOLD_INR}). "
            "Additional explicit approval is required: confirm via "
            "`POST /api/orders/confirmations/{confirmation_id}/confirm-high-value` "
            "or pass `confirm_high_value=true` to `place_order` ONLY after explicit user approval."
            if requires_extra
            else "Review the preview and explicitly confirm to place this order."
        ),
    }


def _load_valid_confirmation(db: Session, user: User, confirmation_id: str) -> OrderConfirmation:
    confirmation = db.get(OrderConfirmation, confirmation_id.strip())
    if confirmation is None or confirmation.user_id != user.id:
        raise DomainError(
            "Confirmation ID not found for this user.",
            code="CONFIRMATION_NOT_FOUND",
            status_code=404,
        )
    if confirmation.is_used:
        raise DomainError(
            "This confirmation ID has already been used.",
            code="CONFIRMATION_ALREADY_USED",
            status_code=409,
        )
    if confirmation.is_invalidated:
        raise DomainError(
            "This confirmation ID was invalidated due to a cart or profile change. Preview the order again.",
            code="CONFIRMATION_INVALIDATED",
            status_code=409,
        )
    if datetime.now(timezone.utc) >= _ensure_utc(confirmation.expires_at):
        raise DomainError(
            "This confirmation ID has expired. Preview the order again.",
            code="CONFIRMATION_EXPIRED",
            status_code=409,
        )
    return confirmation


def confirm_high_value_order(db: Session, user: User, confirmation_id: str) -> dict[str, object]:
    """Explicitly approve the extra confirmation step for orders above INR 2000."""
    confirmation = _load_valid_confirmation(db, user, confirmation_id)
    cart = get_or_create_cart(db, user)
    if cart.id != confirmation.cart_id or cart.version != confirmation.cart_version:
        raise DomainError(
            "Your cart changed since this preview. Preview the order again.",
            code="CART_CHANGED",
            status_code=409,
        )
    current_hash = compute_cart_hash(
        cart.items,
        confirmation.delivery_address,
        confirmation.delivery_lat,
        confirmation.delivery_lng,
    )
    if current_hash != confirmation.cart_hash:
        raise DomainError(
            "Your cart contents no longer match this preview. Preview the order again.",
            code="CART_CHANGED",
            status_code=409,
        )

    confirmation.extra_confirmed = True
    db.commit()
    return {
        "confirmation_id": confirmation.id,
        "total_amount": confirmation.total_amount,
        "requires_extra_confirmation": confirmation.requires_extra_confirmation,
        "extra_confirmed": True,
        "message": "High-value order confirmation recorded. You may now place the order.",
    }


def serialize_order(order: Order) -> dict[str, object]:
    """Serialize an order with items and full lifecycle event timeline."""
    return {
        "id": order.id,
        "user_id": order.user_id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": order.restaurant.name if order.restaurant else None,
        "confirmation_id": order.confirmation_id,
        "status": order.status,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "tax": order.tax,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "delivery_lat": order.delivery_lat,
        "delivery_lng": order.delivery_lng,
        "distance_km": order.distance_km,
        "eta_minutes": order.eta_minutes,
        "cancellation_reason": order.cancellation_reason,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            }
            for item in order.items
        ],
        "events": [
            {
                "status": event.status,
                "note": event.note,
                "created_at": event.created_at.isoformat(),
            }
            for event in sorted(order.events, key=lambda e: e.created_at)
        ],
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }


def place_order(
    db: Session,
    user: User,
    *,
    confirmation_id: str,
    extra_confirmation: bool = False,
) -> dict[str, object]:
    """Atomically consume a valid single-use confirmation and create the order.

    Uses a conditional SQL UPDATE so concurrent duplicate requests for the same
    `confirmation_id` cannot both succeed on PostgreSQL.
    """
    if not confirmation_id or not confirmation_id.strip():
        raise DomainError(
            "A valid confirmation_id from preview_order is required.",
            code="CONFIRMATION_REQUIRED",
            status_code=422,
        )

    clean_cfm_id = confirmation_id.strip()
    confirmation = _load_valid_confirmation(db, user, clean_cfm_id)
    cart = get_or_create_cart(db, user)

    if cart.id != confirmation.cart_id or cart.version != confirmation.cart_version:
        raise DomainError(
            "Cart changed after preview. Confirmation is no longer valid.",
            code="CART_CHANGED",
            status_code=409,
        )

    restaurant, subtotal, delivery_fee, tax, max_prep = _validate_cart_for_checkout(user, cart)
    total_amount = subtotal + delivery_fee + tax

    current_hash = compute_cart_hash(
        cart.items,
        confirmation.delivery_address,
        confirmation.delivery_lat,
        confirmation.delivery_lng,
    )
    if (
        current_hash != confirmation.cart_hash
        or total_amount != confirmation.total_amount
        or restaurant.id != confirmation.restaurant_id
    ):
        raise DomainError(
            "Cart contents or totals no longer match the previewed confirmation.",
            code="CART_CHANGED",
            status_code=409,
        )

    if total_amount > HIGH_VALUE_THRESHOLD_INR and not (
        confirmation.extra_confirmed or extra_confirmation
    ):
        raise DomainError(
            f"Orders above INR {HIGH_VALUE_THRESHOLD_INR} require additional explicit confirmation.",
            code="HIGH_VALUE_CONFIRMATION_REQUIRED",
            status_code=409,
            details={
                "confirmation_id": confirmation.id,
                "total_amount": total_amount,
                "threshold_inr": HIGH_VALUE_THRESHOLD_INR,
            },
        )

    now = datetime.now(timezone.utc)

    # Atomic conditional claim on the confirmation row (prevents TOCTOU / double-submit).
    claim_stmt = (
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == clean_cfm_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.is_used.is_(False),
            OrderConfirmation.is_invalidated.is_(False),
            OrderConfirmation.expires_at > now,
        )
        .values(
            is_used=True,
            used_at=now,
            extra_confirmed=True if (confirmation.extra_confirmed or extra_confirmation) else False,
        )
        .execution_options(synchronize_session=False)
    )
    claim_result = db.execute(claim_stmt)
    if (claim_result.rowcount or 0) != 1:
        db.rollback()
        # Re-read state so caller receives the precise conflict error
        _load_valid_confirmation(db, user, clean_cfm_id)
        raise DomainError(
            "This confirmation ID could not be consumed because it is no longer valid.",
            code="CONFIRMATION_ALREADY_USED",
            status_code=409,
        )
    db.expire(confirmation)

    distance_km, eta_minutes = estimate_eta(
        restaurant.lat,
        restaurant.lng,
        confirmation.delivery_lat,
        confirmation.delivery_lng,
        max_prep,
    )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax=tax,
        total_amount=total_amount,
        delivery_address=confirmation.delivery_address,
        delivery_lat=confirmation.delivery_lat,
        delivery_lng=confirmation.delivery_lng,
        distance_km=distance_km,
        eta_minutes=eta_minutes,
        created_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()

    for item in sorted(cart.items, key=lambda i: i.dish_id):
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish.id,
                dish_name=item.dish.name,
                quantity=item.quantity,
                unit_price=item.dish.price,
                line_total=item.dish.price * item.quantity,
            )
        )

    note = "Order placed after user confirmation."
    if total_amount > HIGH_VALUE_THRESHOLD_INR:
        note = "High-value order (> INR 2000) placed after additional confirmation."
    db.add(OrderEvent(order_id=order.id, status="PLACED", note=note, created_at=now))

    # Clear cart and invalidate any remaining confirmations atomically in the same transaction
    cart.items.clear()
    cart.version += 1
    cart.updated_at = now
    invalidate_user_confirmations(db, user.id)

    db.commit()
    return get_order(db, user, order.id)


def _load_user_order(db: Session, user: User, order_id: str) -> Order:
    stmt = (
        select(Order)
        .options(
            selectinload(Order.restaurant),
            selectinload(Order.items),
            selectinload(Order.events),
        )
        .where(Order.id == order_id.strip(), Order.user_id == user.id)
    )
    order = db.execute(stmt).scalar_one_or_none()
    if order is None:
        raise DomainError("Order not found.", code="ORDER_NOT_FOUND", status_code=404)
    return order


def get_order(db: Session, user: User, order_id: str, *, auto_advance: bool = True) -> dict[str, object]:
    """Track a single order owned by the authenticated user (applies due simulator transitions)."""
    order = _load_user_order(db, user, order_id)
    if auto_advance:
        apply_automatic_transitions(db, order)
    return serialize_order(order)


def list_orders(db: Session, user: User, *, auto_advance: bool = True) -> list[dict[str, object]]:
    """List all orders belonging to the authenticated user (newest first)."""
    stmt = (
        select(Order)
        .options(
            selectinload(Order.restaurant),
            selectinload(Order.items),
            selectinload(Order.events),
        )
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    )
    orders = db.execute(stmt).scalars().all()
    if auto_advance:
        for order in orders:
            apply_automatic_transitions(db, order)
    return [serialize_order(order) for order in orders]


def advance_order(db: Session, user: User, order_id: str, note: str | None = None) -> dict[str, object]:
    """Internal simulator helper to advance an order one valid lifecycle step.

    Not exposed to MCP callers or arbitrary user requests.
    """
    order = _load_user_order(db, user, order_id)
    if order.status == "CANCELLED":
        raise DomainError(
            "Cancelled orders cannot be advanced.",
            code="INVALID_STATUS_TRANSITION",
            status_code=409,
        )
    next_status = NEXT_ORDER_STATUS.get(order.status)
    if next_status is None:
        raise DomainError(
            f"Order is already in terminal status '{order.status}'.",
            code="INVALID_STATUS_TRANSITION",
            status_code=409,
        )
    now = datetime.now(timezone.utc)
    order.status = next_status
    order.updated_at = now
    db.add(
        OrderEvent(
            order_id=order.id,
            status=next_status,
            note=(note or f"Order transitioned to '{next_status}'.").strip()[:255],
            created_at=now,
        )
    )
    db.commit()
    return get_order(db, user, order.id, auto_advance=False)


def cancel_order(
    db: Session,
    user: User,
    order_id: str,
    *,
    reason: str | None = None,
) -> dict[str, object]:
    """Cancel an order owned by the authenticated user if still cancellable."""
    order = _load_user_order(db, user, order_id)
    apply_automatic_transitions(db, order)
    if order.status == "CANCELLED":
        raise DomainError("Order is already cancelled.", code="ALREADY_CANCELLED", status_code=409)
    if order.status not in CANCELLABLE_STATUSES:
        raise DomainError(
            f"Order in status '{order.status}' can no longer be cancelled.",
            code="ORDER_NOT_CANCELLABLE",
            status_code=409,
            details={"status": order.status, "cancellable_statuses": sorted(CANCELLABLE_STATUSES)},
        )
    now = datetime.now(timezone.utc)
    clean_reason = (reason or "Cancelled by user.").strip()[:255]
    order.status = "CANCELLED"
    order.cancellation_reason = clean_reason
    order.updated_at = now
    db.add(OrderEvent(order_id=order.id, status="CANCELLED", note=clean_reason, created_at=now))
    db.commit()
    return get_order(db, user, order.id, auto_advance=False)
