-- Migration 20261130165000: Per-role unmark-paid allow list (#471 access rights)
-- Description: tenant.unmark_paid_roles JSONB; backfill from unmark_paid_managers_only
-- Date: 2026-11-30 16:50:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS unmark_paid_roles JSONB;

-- Default strict: owner + admin. When managers-only was turned off, include waiter.
UPDATE tenant
SET unmark_paid_roles = '["owner", "admin"]'::jsonb
WHERE unmark_paid_roles IS NULL
  AND COALESCE(unmark_paid_managers_only, TRUE) = TRUE;

UPDATE tenant
SET unmark_paid_roles = '["owner", "admin", "waiter"]'::jsonb
WHERE unmark_paid_roles IS NULL
  AND COALESCE(unmark_paid_managers_only, TRUE) = FALSE;
