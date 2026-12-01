-- Migration 20261130163800: Restrict unmark-paid to owner/admin by default (#471)
-- Description: Tenant toggle unmark_paid_managers_only (default TRUE = strict cash control)
-- Date: 2026-11-30 16:38:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS unmark_paid_managers_only BOOLEAN NOT NULL DEFAULT TRUE;
