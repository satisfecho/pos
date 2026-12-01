-- Migration 20261130214849: Owner onboarding checklist (#463)
-- Description: Per-user checklist dismiss + tenant cash-only payments ack
-- Date: 2026-11-30 21:48:49

ALTER TABLE "user"
ADD COLUMN IF NOT EXISTS onboarding_checklist_dismissed_at TIMESTAMPTZ NULL;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS cash_only_payments_ack BOOLEAN NOT NULL DEFAULT FALSE;
