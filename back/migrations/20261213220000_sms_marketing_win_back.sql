-- Migration 20261213220000: SMS marketing consent + win-back (#592)
-- Description: Tenant SMS marketing settings; per-phone opt-in/out; reservation consent flag
-- Date: 2026-12-13 22:00:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS sms_marketing_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS sms_win_back_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS sms_win_back_days INTEGER NOT NULL DEFAULT 60;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS sms_consent_text TEXT;

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS sms_twilio_from VARCHAR(32);

ALTER TABLE reservation
ADD COLUMN IF NOT EXISTS sms_marketing_consent BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS sms_marketing_contact (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    phone_e164 VARCHAR(40) NOT NULL,
    display_name VARCHAR(200),
    opted_in BOOLEAN NOT NULL DEFAULT TRUE,
    unsubscribe_token VARCHAR(64) NOT NULL,
    last_win_back_sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_sms_marketing_contact_tenant_phone UNIQUE (tenant_id, phone_e164),
    CONSTRAINT uq_sms_marketing_contact_unsub_token UNIQUE (unsubscribe_token)
);

CREATE INDEX IF NOT EXISTS idx_sms_marketing_contact_tenant_opted
    ON sms_marketing_contact (tenant_id, opted_in);

CREATE INDEX IF NOT EXISTS idx_sms_marketing_contact_unsub
    ON sms_marketing_contact (unsubscribe_token);
