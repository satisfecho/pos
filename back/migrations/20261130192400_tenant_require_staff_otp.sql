-- Migration 20261130192400: Tenant enforce staff 2FA (#481 / #401 follow-up)
-- Description: require_staff_otp (default FALSE) - staff must enable TOTP when on
-- Date: 2026-11-30 19:24:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS require_staff_otp BOOLEAN NOT NULL DEFAULT FALSE;
