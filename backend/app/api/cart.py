"""Authenticated cart endpoints scoped strictly to the current user."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.commerce import AddToCartRequest, UpdateCartItemRequest
from app.services import cart as cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("")
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return the authenticated user's cart."""
    return cart_service.serialize_cart(cart_service.get_or_create_cart(db, current_user), current_user)


@router.post("/items")
def add_to_cart(
    payload: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Add a dish to the user's cart after enforcing open, diet, allergen, and budget rules."""
    return cart_service.add_item_to_cart(
        db,
        current_user,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        replace_cart=payload.replace_cart,
    )


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Update a dish's quantity (`0` removes it). Invalidates prior confirmations."""
    return cart_service.update_cart_item_quantity(
        db,
        current_user,
        dish_id=dish_id,
        quantity=payload.quantity,
    )


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Remove a dish from the cart. Invalidates prior confirmations."""
    return cart_service.remove_cart_item(db, current_user, dish_id=dish_id)


@router.delete("")
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Empty the user's cart. Invalidates prior confirmations."""
    return cart_service.clear_cart(db, current_user)
