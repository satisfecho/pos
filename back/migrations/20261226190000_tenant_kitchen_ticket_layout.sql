-- Migration: tenant kitchen_ticket_layout (#674)
-- Description: Optional compact kitchen/bar ticket layout (classic remains default).
-- Date: 2026-12-26

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS kitchen_ticket_layout VARCHAR(16) NOT NULL DEFAULT 'classic';

COMMENT ON COLUMN tenant.kitchen_ticket_layout IS
    'Kitchen/bar ticket layout: classic (default, long header) or compact (station, time, table/order type, items, short order number). Guest bills and receipts stay on their current layouts.';
