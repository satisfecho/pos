-- Migration 20261205100100: Optional dish-ready mass broadcast (#497)
-- Description: Tenant flag to broadcast ready/pickup alerts to all floor roles
-- Date: 2026-12-05 10:01:00

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS dish_ready_alert_broadcast BOOLEAN NOT NULL DEFAULT FALSE;
