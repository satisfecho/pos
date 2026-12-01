-- Migration 20261201220000: Platform support WhatsApp contacts
-- Description: Named contacts (e.g. Yoel, Ralf) for dashboard Need help? WhatsApp buttons
-- Date: 2026-12-01 22:00:00

CREATE TABLE IF NOT EXISTS platform_support_contact (
    id SERIAL PRIMARY KEY,
    display_name VARCHAR(80) NOT NULL,
    whatsapp VARCHAR(32) NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_platform_support_contact_sort
    ON platform_support_contact (sort_order, id);
