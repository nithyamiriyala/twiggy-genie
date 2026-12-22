"""Authenticated order preview, confirmation, placement, tracking, and lifecycle endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.commerce import (
    AdvanceOrderRequest,
    CancelOrderRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
)
from app.services import orders as order_service

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview")
def preview_order(
    payload: PreviewOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate cart and issue a fresh, unexpired, single-use confirmation ID."""
    return order_service.preview_order(
        db,
        current_user,
        delivery_address=payload.delivery_address,
        delivery_lat=payload.delivery_lat,
        delivery_lng=payload.delivery_lng,
    )


@router.post("/confirmations/{confirmation_id}/confirm-high-value")
def confirm_high_value(
    confirmation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Record explicit additional confirmation for orders above INR 2000."""
    return order_service.confirm_high_value_order(db, current_user, confirmation_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Place an order using a valid, unexpired, single-use confirmation ID."""
    return order_service.place_order(
        db,
        current_user,
        confirmation_id=payload.confirmation_id,
        extra_confirmation=payload.extra_confirmation,
    )


@router.get("")
def list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List orders belonging to the authenticated user."""
    orders = order_service.list_orders(db, current_user)
    return {"count": len(orders), "orders": orders}


@router.get("/{order_id}")
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Track a single order owned by the authenticated user."""
    return order_service.get_order(db, current_user, order_id)


@router.post("/{order_id}/advance")
def advance_order(
    order_id: str,
    payload: AdvanceOrderRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Disallowed for ordinary users: order progression is driven by the automatic simulator."""
    from app.core.errors import DomainError

    raise DomainError(
        "Order status transitions are managed automatically by the fulfillment simulator.",
        code="SIMULATOR_MANAGED_STATUS",
        status_code=403,
    )


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    payload: CancelOrderRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Cancel an order owned by the authenticated user if still cancellable."""
    return order_service.cancel_order(
        db,
        current_user,
        order_id,
        reason=payload.reason if payload else None,
    )
