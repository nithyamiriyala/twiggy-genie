"""Typed Pydantic output schemas for all Twiggy Genie MCP tools.

Used as return type annotations on `@mcp_server.tool` functions so `tools/list`
exposes complete, discoverable `outputSchema` definitions alongside `inputSchema`.
"""

from typing import Any

from pydantic import BaseModel, Field


class McpErrorDetail(BaseModel):
    code: str
    message: str
    status_code: int
    details: dict[str, Any] = Field(default_factory=dict)


class McpBaseOutput(BaseModel):
    ok: bool
    error: McpErrorDetail | None = None


class SafeDishSummary(BaseModel):
    id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    eta_minutes: int
    rating: float


class MenuDishItem(SafeDishSummary):
    restaurant_id: str
    distance_km: float
    diet_safe: bool
    allergen_safe: bool
    conflicting_allergens: list[str]
    is_safe_for_user: bool


class RestaurantSearchResult(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    safe_dish_count: int
    matched_dish_count: int = 0
    sample_safe_dishes: list[SafeDishSummary]
    min_eta_minutes: int
    description_excluded_for_safety: bool = True


class RestaurantMenuHeader(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    open_hours: str
    is_open: bool
    rating: float
    price_band: int
    description_excluded_for_safety: bool = True


class CartItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    quantity: int
    unit_price: int
    prep_minutes: int
    line_total: int


class CartOut(BaseModel):
    cart_id: str
    user_id: str
    version: int
    restaurant_id: str | None
    restaurant_name: str | None
    restaurant_is_open: bool | None
    items: list[CartItemOut]
    item_count: int
    subtotal: int
    delivery_fee: int
    tax: int
    total_amount: int
    budget: int | None
    within_budget: bool
    requires_extra_confirmation: bool
    distance_km: float | None
    eta_minutes: int | None
    updated_at: str | None


class PreviewItemOut(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    expires_at: str
    cart_version: int
    restaurant_id: str
    restaurant_name: str
    items: list[PreviewItemOut]
    delivery_address: str
    delivery_lat: float
    delivery_lng: float
    subtotal: int
    delivery_fee: int
    tax: int
    total_amount: int
    distance_km: float
    eta_minutes: int
    requires_extra_confirmation: bool
    extra_confirmed: bool
    message: str


class OrderEventOut(BaseModel):
    status: str
    note: str
    created_at: str


class OrderOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str | None
    confirmation_id: str
    status: str
    subtotal: int
    delivery_fee: int
    tax: int
    total_amount: int
    delivery_address: str
    delivery_lat: float
    delivery_lng: float
    distance_km: float
    eta_minutes: int
    cancellation_reason: str | None
    items: list[PreviewItemOut]
    events: list[OrderEventOut]
    created_at: str
    updated_at: str


class SearchRestaurantsOutput(McpBaseOutput):
    city: str | None = None
    enforced_diet: str | None = None
    enforced_allergens: list[str] = Field(default_factory=list)
    count: int = 0
    restaurants: list[RestaurantSearchResult] = Field(default_factory=list)


class GetMenuOutput(McpBaseOutput):
    restaurant: RestaurantMenuHeader | None = None
    enforced_diet: str | None = None
    enforced_allergens: list[str] = Field(default_factory=list)
    count: int = 0
    dishes: list[MenuDishItem] = Field(default_factory=list)


class CartMutationOutput(McpBaseOutput):
    cart: CartOut | None = None


class UpdateCartOutput(McpBaseOutput):
    action: str | None = None
    cart: CartOut | None = None


class ViewCartOutput(McpBaseOutput):
    cart: CartOut | None = None
    constraints_valid: bool = True
    violations: list[str] = Field(default_factory=list)


class PreviewOrderOutput(McpBaseOutput):
    preview: OrderPreviewOut | None = None


class PlaceOrderOutput(McpBaseOutput):
    order: OrderOut | None = None
    high_value_threshold_inr: int = 2000


class TrackOrderOutput(McpBaseOutput):
    order: OrderOut | None = None


class CancelOrderOutput(McpBaseOutput):
    order: OrderOut | None = None
