-- Migration: tenant precuenta_print_disclaimer_mode (#475)
-- Description: Guest bill / pre-cuenta non-fiscal print disclaimer (auto|on|off; auto = on for ES).
-- Date: 2026-11-30

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS precuenta_print_disclaimer_mode VARCHAR(8) NOT NULL DEFAULT 'auto';

COMMENT ON COLUMN tenant.precuenta_print_disclaimer_mode IS
    'auto (default: on when country/fiscal ES), on, or off: show non-invoice disclaimer on pre-cuenta / guest receipt prints';
