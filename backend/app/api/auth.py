"""Authentication endpoints and mandatory `POST /api/eval/token` contract."""

from collections import defaultdict, deque
import secrets
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models import User
from app.schemas.commerce import (
    EvalTokenRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.services.cart import invalidate_user_confirmations
from app.services.policy import default_coordinates_for_city, normalize_allergens

router = APIRouter(prefix="/api", tags=["auth"])

# Bounded in-memory sliding-window rate limiter for POST /api/eval/token
_eval_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _enforce_eval_rate_limit(request: Request) -> None:
    """Protect POST /api/eval/token from abuse while allowing normal eval bursts."""
    settings = get_settings()
    limit = settings.eval_token_rate_limit_per_minute
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    client_ip = forwarded or (request.client.host if request.client else "unknown")
    now = time.monotonic()
    bucket = _eval_rate_buckets[client_ip]
    while bucket and (now - bucket[0]) > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        raise DomainError(
            "Too many evaluation token requests. Please retry in a minute.",
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
        )
    bucket.append(now)


def _serialize_user(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        diet=user.diet,  # type: ignore[arg-type]
        allergens=user.allergens or [],
        city=user.city,
        budget=user.budget,
        address=user.address,
        lat=user.lat,
        lng=user.lng,
        is_eval_user=user.is_eval_user,
    )


def _issue_token_response(user: User) -> TokenResponse:
    token, expires_at = create_access_token(
        user.id,
        extra_claims={"diet": user.diet, "city": user.city, "is_eval": user.is_eval_user},
    )
    return TokenResponse(
        token=token,
        access_token=token,
        token_type="bearer",
        expires_at=expires_at.isoformat(),
        user=_serialize_user(user),
    )


@router.post("/eval/token", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(
    payload: EvalTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Mandatory contract: create a fresh user with constraints and return a bearer JWT."""
    _enforce_eval_rate_limit(request)
    city = payload.city.strip()
    default_lat, default_lng = default_coordinates_for_city(city)
    lat = payload.lat if payload.lat is not None else default_lat
    lng = payload.lng if payload.lng is not None else default_lng
    address = (payload.address or f"{city} City Center").strip()

    unique_email = f"eval-{uuid4().hex}@twiggy.local"
    random_password = secrets.token_urlsafe(32)

    user = User(
        email=unique_email,
        password_hash=hash_password(random_password),
        full_name="Eval User",
        diet=payload.diet,
        allergens=normalize_allergens(payload.allergens),
        city=city,
        budget=payload.budget,
        address=address,
        lat=lat,
        lng=lng,
        is_eval_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_token_response(user)


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new user account with Argon2 password hashing."""
    existing = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if existing is not None:
        raise DomainError(
            "An account with this email already exists.",
            code="EMAIL_ALREADY_REGISTERED",
            status_code=409,
        )

    city = payload.city.strip()
    default_lat, default_lng = default_coordinates_for_city(city)
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        diet=payload.diet,
        allergens=normalize_allergens(payload.allergens),
        city=city,
        budget=payload.budget,
        address=(payload.address or f"{city} City Center").strip(),
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        is_eval_user=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _issue_token_response(user)


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user and return a JWT bearer token."""
    user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise DomainError(
            "Invalid email or password.",
            code="INVALID_CREDENTIALS",
            status_code=401,
        )
    return _issue_token_response(user)


@router.get("/auth/me", response_model=UserProfileResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile."""
    return _serialize_user(current_user)


@router.patch("/auth/me", response_model=UserProfileResponse)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update the authenticated user's profile and invalidate active confirmations."""
    invalidate = False

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.diet is not None and payload.diet != current_user.diet:
        current_user.diet = payload.diet
        invalidate = True
    if payload.allergens is not None:
        cleaned = normalize_allergens(payload.allergens)
        if cleaned != normalize_allergens(current_user.allergens):
            current_user.allergens = cleaned
            invalidate = True
    if payload.city is not None:
        current_user.city = payload.city.strip()
        if payload.lat is None and payload.lng is None:
            lat, lng = default_coordinates_for_city(current_user.city)
            current_user.lat = lat
            current_user.lng = lng
            invalidate = True
    if payload.clear_budget:
        if current_user.budget is not None:
            current_user.budget = None
            invalidate = True
    elif payload.budget is not None and payload.budget != current_user.budget:
        current_user.budget = payload.budget
        invalidate = True
    if payload.address is not None and payload.address.strip() != current_user.address:
        current_user.address = payload.address.strip()
        invalidate = True
    if payload.lat is not None and payload.lat != current_user.lat:
        current_user.lat = payload.lat
        invalidate = True
    if payload.lng is not None and payload.lng != current_user.lng:
        current_user.lng = payload.lng
        invalidate = True

    if invalidate:
        invalidate_user_confirmations(db, current_user.id)

    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user)
