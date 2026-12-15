-- Platform owner activation + daily usage notifications (#600)
-- Opt-in settings (default off); idempotent per-tenant event markers.
--
-- Note: SQLModel create_all may create this table without PostgreSQL DEFAULT
-- clauses. Always SET DEFAULT + seed with explicit NOT NULL values so deploy
-- does not fail with NotNullViolation on event_* columns.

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
    ALTER COLUMN enabled SET DEFAULT FALSE,
    ALTER COLUMN event_first_menu_item SET DEFAULT TRUE,
    ALTER COLUMN event_first_table SET DEFAULT TRUE,
    ALTER COLUMN event_first_qr_menu SET DEFAULT TRUE,
    ALTER COLUMN event_first_order SET DEFAULT TRUE,
    ALTER COLUMN event_first_staff SET DEFAULT TRUE,
    ALTER COLUMN daily_summary_enabled SET DEFAULT FALSE,
    ALTER COLUMN daily_summary_send_time SET DEFAULT '08:00',
    ALTER COLUMN updated_at SET DEFAULT NOW();

INSERT INTO platform_activation_settings (
    id,
    enabled,
    notify_emails,
    event_first_menu_item,
    event_first_table,
    event_first_qr_menu,
    event_first_order,
    event_first_staff,
    daily_summary_enabled,
    daily_summary_send_time,
    daily_summary_last_sent_on,
    updated_at
)
VALUES (
    1,
    FALSE,
    NULL,
    TRUE,
    TRUE,
    TRUE,
    TRUE,
    TRUE,
    FALSE,
    '08:00',
    NULL,
    NOW()
)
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
