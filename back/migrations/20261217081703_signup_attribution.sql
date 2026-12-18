-- Owner signup attribution: first-touch UTM/referrer/landing on tenant + anonymous register visits.

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS signup_referrer_host VARCHAR(253),
    ADD COLUMN IF NOT EXISTS signup_utm_source VARCHAR(120),
    ADD COLUMN IF NOT EXISTS signup_utm_medium VARCHAR(120),
    ADD COLUMN IF NOT EXISTS signup_utm_campaign VARCHAR(120),
    ADD COLUMN IF NOT EXISTS signup_landing_path VARCHAR(500),
    ADD COLUMN IF NOT EXISTS signup_source_category VARCHAR(32);

CREATE INDEX IF NOT EXISTS ix_tenant_signup_source_category
    ON tenant (signup_source_category);

CREATE INDEX IF NOT EXISTS ix_tenant_signup_referrer_host
    ON tenant (signup_referrer_host);

CREATE TABLE IF NOT EXISTS register_page_visit (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    referrer_host VARCHAR(253),
    utm_source VARCHAR(120),
    utm_medium VARCHAR(120),
    utm_campaign VARCHAR(120),
    landing_path VARCHAR(500),
    source_category VARCHAR(32) NOT NULL DEFAULT 'unknown'
);

CREATE INDEX IF NOT EXISTS ix_register_page_visit_created_at
    ON register_page_visit (created_at);

CREATE INDEX IF NOT EXISTS ix_register_page_visit_source_category
    ON register_page_visit (source_category);
