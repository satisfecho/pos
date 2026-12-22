-- Platform signup congratulations mail (#658)
-- Settings (on, 2-day delay, CC), per-language templates, idempotent send log.

CREATE TABLE IF NOT EXISTS platform_signup_congrats_settings (
    id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    delay_days INT NOT NULL DEFAULT 2,
    cc_email VARCHAR(320),
    eligible_from TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE platform_signup_congrats_settings
    ALTER COLUMN enabled SET DEFAULT TRUE,
    ALTER COLUMN delay_days SET DEFAULT 2,
    ALTER COLUMN updated_at SET DEFAULT NOW();

INSERT INTO platform_signup_congrats_settings (
    id, enabled, delay_days, cc_email, eligible_from, updated_at
)
VALUES (
    1,
    TRUE,
    2,
    'ralf.roeber@amvara.de',
    NOW() - INTERVAL '2 days',
    NOW()
)
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS platform_signup_congrats_template (
    locale VARCHAR(16) PRIMARY KEY,
    subject VARCHAR(200) NOT NULL,
    body_html TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS platform_signup_congrats_log (
    id SERIAL PRIMARY KEY,
    tenant_id INT NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    locale VARCHAR(16) NOT NULL DEFAULT 'en',
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    error_message TEXT,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_platform_signup_congrats_log_tenant UNIQUE (tenant_id)
);

CREATE INDEX IF NOT EXISTS ix_platform_signup_congrats_log_status
    ON platform_signup_congrats_log (status);
