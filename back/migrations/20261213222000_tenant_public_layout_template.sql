-- Migration: tenant public_layout_template + storefront nav flags (#595)
-- Description: Owner-selectable public layout on verified custom domains (menu_first default).
-- Date: 2026-12-13

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS public_layout_template VARCHAR(32) NOT NULL DEFAULT 'menu_first';

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS storefront_nav_about BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS storefront_nav_book BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS storefront_nav_waitlist BOOLEAN NOT NULL DEFAULT TRUE;

COMMENT ON COLUMN tenant.public_layout_template IS
    'menu_first (default: Host / to public menu) or storefront (simple home + nav on verified custom domain)';
