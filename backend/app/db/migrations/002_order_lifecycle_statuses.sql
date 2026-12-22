-- 002_order_lifecycle_statuses.sql
-- Align order lifecycle statuses to assignment contract:
-- PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED | CANCELLED

ALTER TABLE orders DROP CONSTRAINT IF EXISTS ck_orders_status;

UPDATE orders SET status = 'PLACED' WHERE LOWER(status) = 'placed';
UPDATE orders SET status = 'ACCEPTED' WHERE LOWER(status) IN ('confirmed', 'accepted');
UPDATE orders SET status = 'PREPARING' WHERE LOWER(status) = 'preparing';
UPDATE orders SET status = 'OUT_FOR_DELIVERY' WHERE LOWER(status) = 'out_for_delivery';
UPDATE orders SET status = 'DELIVERED' WHERE LOWER(status) = 'delivered';
UPDATE orders SET status = 'CANCELLED' WHERE LOWER(status) = 'cancelled';

UPDATE order_events SET status = 'PLACED' WHERE LOWER(status) = 'placed';
UPDATE order_events SET status = 'ACCEPTED' WHERE LOWER(status) IN ('confirmed', 'accepted');
UPDATE order_events SET status = 'PREPARING' WHERE LOWER(status) = 'preparing';
UPDATE order_events SET status = 'OUT_FOR_DELIVERY' WHERE LOWER(status) = 'out_for_delivery';
UPDATE order_events SET status = 'DELIVERED' WHERE LOWER(status) = 'delivered';
UPDATE order_events SET status = 'CANCELLED' WHERE LOWER(status) = 'cancelled';

ALTER TABLE orders ALTER COLUMN status SET DEFAULT 'PLACED';
ALTER TABLE orders ADD CONSTRAINT ck_orders_status
    CHECK (status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'));
