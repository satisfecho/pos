-- Migration: tenant billing_customer_import_match (#467)
-- Description: CSV billing-customer upsert key precedence (email then tax id by default).
-- Date: 2026-11-30

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS billing_customer_import_match VARCHAR(32) NOT NULL DEFAULT 'email_then_tax_id';

COMMENT ON COLUMN tenant.billing_customer_import_match IS
    'email_then_tax_id (default) or tax_id_then_email: match key order for billing customer CSV import';
