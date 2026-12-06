-- Migration: tenant waiter_floor_recent_orders_limit (#547)
-- Description: How many recent orders to show on Waiter floor table detail (0 = hide).
-- Date: 2026-12-06

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS waiter_floor_recent_orders_limit INTEGER NOT NULL DEFAULT 5;

COMMENT ON COLUMN tenant.waiter_floor_recent_orders_limit IS
    'Waiter floor table detail: recent order history rows (0-20; default 5; 0 hides)';
