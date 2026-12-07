-- Migration 20261206120030: Waiter service run checklist (#555)
-- Description: Tenant flag, flow/step templates, table/floor override, append-only step events
-- Date: 2026-12-06

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS service_run_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS service_run_default_flow_id INTEGER NULL;

COMMENT ON COLUMN tenant.service_run_enabled IS
    'When true, waiter floor shows service-run checklist for open tables (#555)';
COMMENT ON COLUMN tenant.service_run_default_flow_id IS
    'Default service_run_flow.id for tables without override (#555)';

CREATE TABLE IF NOT EXISTS service_run_flow (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    name VARCHAR(128) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_service_run_flow_tenant
    ON service_run_flow (tenant_id, sort_order, id);

CREATE TABLE IF NOT EXISTS service_run_step (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    flow_id INTEGER NOT NULL REFERENCES service_run_flow(id) ON DELETE CASCADE,
    step_key VARCHAR(64) NOT NULL,
    title VARCHAR(128) NOT NULL,
    instruction VARCHAR(500) NOT NULL DEFAULT '',
    reminders JSONB NOT NULL DEFAULT '[]'::jsonb,
    optional BOOLEAN NOT NULL DEFAULT FALSE,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    trigger_hint VARCHAR(64) NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_service_run_step_flow_key UNIQUE (flow_id, step_key)
);

CREATE INDEX IF NOT EXISTS idx_service_run_step_flow
    ON service_run_step (flow_id, sort_order, id);

CREATE INDEX IF NOT EXISTS idx_service_run_step_tenant
    ON service_run_step (tenant_id, flow_id);

ALTER TABLE "table"
    ADD COLUMN IF NOT EXISTS service_run_flow_id INTEGER NULL
        REFERENCES service_run_flow(id) ON DELETE SET NULL;

COMMENT ON COLUMN "table".service_run_flow_id IS
    'Optional per-table service run flow override (#555)';

ALTER TABLE floor
    ADD COLUMN IF NOT EXISTS service_run_flow_id INTEGER NULL
        REFERENCES service_run_flow(id) ON DELETE SET NULL;

COMMENT ON COLUMN floor.service_run_flow_id IS
    'Optional per-floor service run flow override (#555)';

CREATE TABLE IF NOT EXISTS table_service_step_event (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES "table"(id) ON DELETE CASCADE,
    order_id INTEGER NULL REFERENCES "order"(id) ON DELETE SET NULL,
    flow_id INTEGER NULL REFERENCES service_run_flow(id) ON DELETE SET NULL,
    step_key VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL,
    fulfilled_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    fulfilled_by_user_id INTEGER NULL REFERENCES "user"(id) ON DELETE SET NULL,
    note VARCHAR(280) NULL
);

CREATE INDEX IF NOT EXISTS idx_table_service_step_event_table_time
    ON table_service_step_event (tenant_id, table_id, fulfilled_at DESC);

CREATE INDEX IF NOT EXISTS idx_table_service_step_event_step
    ON table_service_step_event (tenant_id, table_id, step_key, fulfilled_at DESC);

-- Soft FK for tenant default flow (avoid circular create-order issues)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_tenant_service_run_default_flow'
    ) THEN
        ALTER TABLE tenant
            ADD CONSTRAINT fk_tenant_service_run_default_flow
            FOREIGN KEY (service_run_default_flow_id)
            REFERENCES service_run_flow(id)
            ON DELETE SET NULL;
    END IF;
END $$;
