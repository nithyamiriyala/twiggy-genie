-- 001_initial_schema.sql
-- Versioned initial schema for Twiggy Genie (PostgreSQL / Supabase).
-- Preserves original dataset IDs: restaurants (R001-R120), dishes (D0001-D3000).
-- Idempotent: safe to run multiple times.

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(64) PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL DEFAULT 'Twiggy User',
    diet VARCHAR(20) NOT NULL DEFAULT 'veg'
        CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    city VARCHAR(80) NOT NULL,
    budget INTEGER CHECK (budget IS NULL OR budget > 0),
    address VARCHAR(255) NOT NULL DEFAULT 'City Center',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    is_eval_user BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_city ON users (city);

CREATE TABLE IF NOT EXISTS restaurants (
    id VARCHAR(16) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    city VARCHAR(80) NOT NULL,
    cuisine VARCHAR(80) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    rating DOUBLE PRECISION NOT NULL CHECK (rating BETWEEN 0 AND 5),
    open_hours VARCHAR(32) NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    price_band INTEGER NOT NULL CHECK (price_band BETWEEN 1 AND 4)
);
CREATE INDEX IF NOT EXISTS ix_restaurants_name ON restaurants (name);
CREATE INDEX IF NOT EXISTS ix_restaurants_city ON restaurants (city);
CREATE INDEX IF NOT EXISTS ix_restaurants_cuisine ON restaurants (cuisine);
CREATE INDEX IF NOT EXISTS ix_restaurants_is_open ON restaurants (is_open);

CREATE TABLE IF NOT EXISTS dishes (
    id VARCHAR(16) PRIMARY KEY,
    restaurant_id VARCHAR(16) NOT NULL REFERENCES restaurants (id) ON DELETE CASCADE,
    name VARCHAR(160) NOT NULL,
    veg_type VARCHAR(16) NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly BOOLEAN NOT NULL DEFAULT FALSE,
    spice_level INTEGER NOT NULL CHECK (spice_level BETWEEN 0 AND 5),
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    price INTEGER NOT NULL CHECK (price > 0),
    prep_minutes INTEGER NOT NULL CHECK (prep_minutes > 0),
    rating DOUBLE PRECISION NOT NULL CHECK (rating BETWEEN 0 AND 5)
);
CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_id ON dishes (restaurant_id);
CREATE INDEX IF NOT EXISTS ix_dishes_name ON dishes (name);
CREATE INDEX IF NOT EXISTS ix_dishes_veg_type ON dishes (veg_type);
CREATE INDEX IF NOT EXISTS ix_dishes_jain_friendly ON dishes (jain_friendly);
CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_price ON dishes (restaurant_id, price);

CREATE TABLE IF NOT EXISTS carts (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE,
    version INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_carts_user_id ON carts (user_id);

CREATE TABLE IF NOT EXISTS cart_items (
    id VARCHAR(64) PRIMARY KEY,
    cart_id VARCHAR(64) NOT NULL REFERENCES carts (id) ON DELETE CASCADE,
    dish_id VARCHAR(16) NOT NULL REFERENCES dishes (id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    CONSTRAINT uq_cart_items_cart_dish UNIQUE (cart_id, dish_id)
);
CREATE INDEX IF NOT EXISTS ix_cart_items_cart_id ON cart_items (cart_id);
CREATE INDEX IF NOT EXISTS ix_cart_items_dish_id ON cart_items (dish_id);

CREATE TABLE IF NOT EXISTS order_confirmations (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    cart_id VARCHAR(64) NOT NULL REFERENCES carts (id) ON DELETE CASCADE,
    restaurant_id VARCHAR(16) NOT NULL REFERENCES restaurants (id),
    cart_version INTEGER NOT NULL,
    cart_hash VARCHAR(64) NOT NULL,
    delivery_address VARCHAR(255) NOT NULL,
    delivery_lat DOUBLE PRECISION NOT NULL,
    delivery_lng DOUBLE PRECISION NOT NULL,
    subtotal INTEGER NOT NULL,
    delivery_fee INTEGER NOT NULL DEFAULT 0,
    tax INTEGER NOT NULL DEFAULT 0,
    total_amount INTEGER NOT NULL,
    requires_extra_confirmation BOOLEAN NOT NULL DEFAULT FALSE,
    extra_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    is_used BOOLEAN NOT NULL DEFAULT FALSE,
    is_invalidated BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    used_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_order_confirmations_user_id ON order_confirmations (user_id);
CREATE INDEX IF NOT EXISTS ix_order_confirmations_cart_id ON order_confirmations (cart_id);

CREATE TABLE IF NOT EXISTS orders (
    id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    restaurant_id VARCHAR(16) NOT NULL REFERENCES restaurants (id),
    confirmation_id VARCHAR(64) NOT NULL UNIQUE REFERENCES order_confirmations (id),
    status VARCHAR(32) NOT NULL DEFAULT 'placed'
        CHECK (status IN ('placed', 'confirmed', 'preparing', 'out_for_delivery', 'delivered', 'cancelled')),
    subtotal INTEGER NOT NULL,
    delivery_fee INTEGER NOT NULL DEFAULT 0,
    tax INTEGER NOT NULL DEFAULT 0,
    total_amount INTEGER NOT NULL CHECK (total_amount >= 0),
    delivery_address VARCHAR(255) NOT NULL,
    delivery_lat DOUBLE PRECISION NOT NULL,
    delivery_lng DOUBLE PRECISION NOT NULL,
    distance_km DOUBLE PRECISION NOT NULL,
    eta_minutes INTEGER NOT NULL,
    cancellation_reason VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders (user_id);
CREATE INDEX IF NOT EXISTS ix_orders_restaurant_id ON orders (restaurant_id);
CREATE INDEX IF NOT EXISTS ix_orders_status ON orders (status);

CREATE TABLE IF NOT EXISTS order_items (
    id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    dish_id VARCHAR(16) NOT NULL REFERENCES dishes (id),
    dish_name VARCHAR(160) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items (order_id);

CREATE TABLE IF NOT EXISTS order_events (
    id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL,
    note VARCHAR(255) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_order_events_order_id ON order_events (order_id);
