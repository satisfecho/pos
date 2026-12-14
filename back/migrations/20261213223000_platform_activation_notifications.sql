-- Platform owner activation + daily usage notifications (#600)
-- Opt-in settings (default off); idempotent per-tenant event markers.

CREATE TABLE IF NOT EXISTS platform_activation_settings (
    id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    notify_emails TEXT,
    event_first_menu_item BOOLEAN NOT NULL DEFAULT TRUE,
    event_first_table BOOLEAN NOT NULL DEFAULT TRUE,
    event_first_qr_menu BOOLEAN NOT NULL DEFAULT TRUE,
    event_first_order BOOLEAN NOT NULL DEFAULT TRUE,
    event_first_staff BOOLEAN NOT NULL DEFAULT TRUE,
    daily_summary_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    daily_summary_send_time VARCHAR(5) NOT NULL DEFAULT '08:00',
    daily_summary_last_sent_on DATE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE platform_activation_settings
    ALTER COLUMN updated_at SET DEFAULT NOW();

INSERT INTO platform_activation_settings (id, enabled, updated_at)
VALUES (1, FALSE, NOW())
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS platform_tenant_activation_event (
    id SERIAL PRIMARY KEY,
    tenant_id INT NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    event_key VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    notified_at TIMESTAMPTZ,
    CONSTRAINT uq_platform_tenant_activation_event UNIQUE (tenant_id, event_key)
);

CREATE INDEX IF NOT EXISTS ix_platform_tenant_activation_event_pending
    ON platform_tenant_activation_event (notified_at)
    WHERE notified_at IS NULL;
