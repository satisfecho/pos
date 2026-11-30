-- Migration 20261130180000: Strict must-pay-to-close tenant settings (#465)
-- Description: Optional block unpaid close/finish/soft-delete; channel toggles + override
-- Date: 2026-11-30 18:00:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS strict_must_pay_to_close BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS strict_must_pay_dine_in BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS strict_must_pay_takeaway BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS strict_must_pay_delivery BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS strict_must_pay_allow_override BOOLEAN NOT NULL DEFAULT TRUE;
