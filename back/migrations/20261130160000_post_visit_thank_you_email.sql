-- Migration 20261130160000: Post-visit thank-you email (#462)
-- Description: Tenant toggle (default off) + idempotency stamp on reservation
-- Date: 2026-11-30 16:00:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS post_visit_thank_you_email_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE reservation
ADD COLUMN IF NOT EXISTS thank_you_email_sent_at TIMESTAMPTZ;
