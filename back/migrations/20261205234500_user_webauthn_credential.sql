-- Migration: WebAuthn / passkey credentials per staff user (#517)
-- Description: Store public credentials for platform authenticator signup/login.
-- Date: 2026-12-05

CREATE TABLE IF NOT EXISTS user_webauthn_credential (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    credential_id TEXT NOT NULL,
    public_key TEXT NOT NULL,
    sign_count BIGINT NOT NULL DEFAULT 0,
    transports TEXT,
    device_type VARCHAR(32),
    backed_up BOOLEAN NOT NULL DEFAULT FALSE,
    friendly_name VARCHAR(128),
    aaguid VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMPTZ,
    CONSTRAINT uq_user_webauthn_credential_id UNIQUE (credential_id)
);

CREATE INDEX IF NOT EXISTS idx_user_webauthn_credential_user_id
    ON user_webauthn_credential (user_id);
