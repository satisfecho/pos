-- Migration: Refresh token families for rotation and reuse detection (#597)
-- Description: Persist current refresh jti per login family so spent tokens cannot be reused.
-- Date: 2026-12-13

CREATE TABLE IF NOT EXISTS refresh_token_family (
    id VARCHAR(36) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    current_jti VARCHAR(36) NOT NULL,
    revoked_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_refresh_token_family_user_id
    ON refresh_token_family (user_id);

CREATE INDEX IF NOT EXISTS idx_refresh_token_family_current_jti
    ON refresh_token_family (current_jti);
