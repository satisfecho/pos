-- Migration: tenant staff_home_mode (#510)
-- Description: Opt-in staff landing after login: dashboard (default) or tables floor canvas.
-- Date: 2026-12-05

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS staff_home_mode VARCHAR(32) NOT NULL DEFAULT 'dashboard';

COMMENT ON COLUMN tenant.staff_home_mode IS
    'dashboard (default) or tables_canvas: staff landing after login / brand home';
