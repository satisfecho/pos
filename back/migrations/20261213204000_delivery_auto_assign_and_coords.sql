-- Migration: Satisfecho Delivery auto-assign + order drop-off coords (#593)
-- Description: Tenant toggle for automatic courier matching; persist delivery lat/lng for staff/courier maps.
-- Date: 2026-12-13

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS delivery_auto_assign_enabled BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN tenant.delivery_auto_assign_enabled IS
    'When true, auto-assign a courier on Satisfecho Delivery create/pay if none set (least open load; manual override via PUT delivery)';

ALTER TABLE "order"
    ADD COLUMN IF NOT EXISTS delivery_latitude DOUBLE PRECISION NULL;

ALTER TABLE "order"
    ADD COLUMN IF NOT EXISTS delivery_longitude DOUBLE PRECISION NULL;

COMMENT ON COLUMN "order".delivery_latitude IS
    'Optional drop-off latitude for staff/courier maps (not exposed on public track)';

COMMENT ON COLUMN "order".delivery_longitude IS
    'Optional drop-off longitude for staff/courier maps (not exposed on public track)';
