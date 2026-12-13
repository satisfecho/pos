-- Migration 20261213210000: tenant guest payment webhook signing secrets
-- Description: Per-tenant Stripe and Revolut webhook secrets for inbound guest pay (#596)
-- Date: 2026-12-13 21:00:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS stripe_webhook_secret TEXT;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS revolut_webhook_secret TEXT;
