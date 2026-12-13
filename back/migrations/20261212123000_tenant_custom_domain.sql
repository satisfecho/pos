-- Migration: Tenant custom domain (BYOD / Host → public menu, #570)
-- Description: Optional hostname per tenant for guest storefront on own domain
-- Date: 2026-12-12

ALTER TABLE tenant ADD COLUMN IF NOT EXISTS custom_domain VARCHAR(253) DEFAULT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS ix_tenant_custom_domain
  ON tenant (custom_domain)
  WHERE custom_domain IS NOT NULL;
