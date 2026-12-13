-- Migration 20261213200000: End-user customer TOTP MFA (#583)
-- Description: otp_secret / otp_enabled on customer; hashed recovery codes (not staff User)
-- Date: 2026-12-13 20:00:00

ALTER TABLE customer
    ADD COLUMN IF NOT EXISTS otp_secret VARCHAR(64),
    ADD COLUMN IF NOT EXISTS otp_enabled BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS customer_otp_recovery_code (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id) ON DELETE CASCADE,
    code_hash VARCHAR(64) NOT NULL,
    used_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_customer_otp_recovery_code_customer_id
    ON customer_otp_recovery_code(customer_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_customer_otp_recovery_code_hash
    ON customer_otp_recovery_code(code_hash);
