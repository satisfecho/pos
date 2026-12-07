-- Migration 20261206113000: Staff email invoice send stamp (#549)
-- Description: Track last successful invoice email so resend can show an honest already-sent hint.
-- Date: 2026-12-06 11:30:00

ALTER TABLE "order"
ADD COLUMN IF NOT EXISTS invoice_email_sent_at TIMESTAMPTZ;
