"""Pydantic request and response schemas for Auth, Eval, Catalog, Cart, and Orders."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]


# --- Auth & Eval Token ---

class EvalTokenRequest(BaseModel):
    diet: DietLiteral
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=2, max_length=80)
    budget: int | None = Field(default=None, gt=0)
    address: str | None = Field(default=None, max_length=255)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str]) -> list[str]:
        return sorted({a.strip().lower() for a in v if a and a.strip()})


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="Twiggy User", min_length=1, max_length=120)
    diet: DietLiteral = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    budget: int | None = Field(default=None, gt=0)
    address: str | None = Field(default=None, max_length=255)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str]) -> list[str]:
        return sorted({a.strip().lower() for a in v if a and a.strip()})


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    diet: DietLiteral | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=80)
    budget: int | None = Field(default=None, gt=0)
    clear_budget: bool = False
    address: str | None = Field(default=None, min_length=1, max_length=255)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return sorted({a.strip().lower() for a in v if a and a.strip()})


class UserProfileResponse(BaseModel):
    id: str
    email: str
    full_name: str
    diet: DietLiteral
    allergens: list[str]
    city: str
    budget: int | None
    address: str
    lat: float
    lng: float
    is_eval_user: bool


class TokenResponse(BaseModel):
    token: str
    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: UserProfileResponse


# --- Cart ---

class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=2, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=50)


# --- Orders ---

class PreviewOrderRequest(BaseModel):
    delivery_address: str | None = Field(default=None, max_length=255)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=4, max_length=64)
    extra_confirmation: bool = False


class AdvanceOrderRequest(BaseModel):
    note: str | None = Field(default=None, max_length=255)


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)
