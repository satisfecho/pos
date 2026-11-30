-- Migration 20261130164100: Restrict soft-delete of paid/completed orders (#472)
-- Description: Tenant toggle delete_paid_orders_owner_only (default TRUE = owner only)
-- Date: 2026-11-30 16:41:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS delete_paid_orders_owner_only BOOLEAN NOT NULL DEFAULT TRUE;
