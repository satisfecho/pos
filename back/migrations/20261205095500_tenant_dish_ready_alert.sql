-- Migration 20261205095500: Tenant dish-ready floor alerts (#496)
-- Description: Enable/disable dish-ready sound + vibrate prefs for waiters
-- Date: 2026-12-05 09:55:00

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS dish_ready_alert_enabled BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS dish_ready_alert_sound VARCHAR(32) NOT NULL DEFAULT 'chime';

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS dish_ready_alert_vibrate BOOLEAN NOT NULL DEFAULT TRUE;
