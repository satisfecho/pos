-- Migration: tenant receipt_merge_identical_items (#650)
-- Description: Guest bills/receipts may print identical lines as one row (default on).
-- Date: 2026-12-19

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS receipt_merge_identical_items BOOLEAN NOT NULL DEFAULT TRUE;

COMMENT ON COLUMN tenant.receipt_merge_identical_items IS
    'When true (default), guest bills and receipts merge identical lines (same product, unit price, notes). Kitchen tickets stay unmerged.';
