-- Migration 20261130170500: Daily owner digest email (#464)
-- Description: Tenant settings (default off) + last-sent calendar day for idempotency
-- Date: 2026-11-30 17:05:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_send_time VARCHAR(5) NOT NULL DEFAULT '07:00';

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_include_unpaid BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_include_low_stock BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_extra_emails TEXT;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS daily_owner_digest_last_sent_on DATE;
