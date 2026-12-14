-- Migration 20261213204500: per-tenant WhatsApp Twilio provider + ContentSid
-- Description: Optional restaurant Twilio credentials (auth token encrypted) and Meta template id (#598)
-- Date: 2026-12-13 20:45:00

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS whatsapp_content_sid VARCHAR(64);

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS whatsapp_twilio_account_sid VARCHAR(64);

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS whatsapp_twilio_from VARCHAR(32);

ALTER TABLE tenant
ADD COLUMN IF NOT EXISTS whatsapp_twilio_auth_token_encrypted TEXT;
