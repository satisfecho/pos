-- Migration: BYOD custom_domain ownership proof (#574)
-- Description: Pending vs verified state + challenge token; resolve only when verified
-- Date: 2026-12-13

ALTER TABLE tenant ADD COLUMN IF NOT EXISTS custom_domain_verified_at TIMESTAMPTZ DEFAULT NULL;
ALTER TABLE tenant ADD COLUMN IF NOT EXISTS custom_domain_challenge VARCHAR(64) DEFAULT NULL;

COMMENT ON COLUMN tenant.custom_domain_verified_at IS
  'Set when DNS TXT or HTTP well-known challenge proves ownership; resolve-host ignores domain until set (#574)';
COMMENT ON COLUMN tenant.custom_domain_challenge IS
  'Public challenge token for DNS TXT / .well-known verification (#574)';
