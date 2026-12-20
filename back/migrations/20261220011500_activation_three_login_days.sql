-- Platform activation: 3 distinct staff login days milestone (#656)
-- Per-event toggle defaults on when the master activation switch is used,
-- matching the other event_* flags. Master remains off.

ALTER TABLE platform_activation_settings
    ADD COLUMN IF NOT EXISTS event_three_login_days BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE platform_activation_settings
    ALTER COLUMN event_three_login_days SET DEFAULT TRUE;

COMMENT ON COLUMN platform_activation_settings.event_three_login_days IS
    'When true (default), email operators once a tenant has successful staff logins on 3 distinct Europe/Madrid calendar days.';
