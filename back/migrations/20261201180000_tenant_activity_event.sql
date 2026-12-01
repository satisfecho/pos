-- Migration 20261201180000: Tenant activity audit (owner + devops)
-- Description: Append-only tenant_activity_event for login fail, staff, floor, cash settings
-- Date: 2026-12-01 18:00:00

CREATE TABLE IF NOT EXISTS tenant_activity_event (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    actor_user_id INTEGER REFERENCES "user"(id) ON DELETE SET NULL,
    action VARCHAR(64) NOT NULL,
    summary VARCHAR(500) NOT NULL DEFAULT '',
    payload JSONB,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tenant_activity_event_tenant_created
    ON tenant_activity_event (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tenant_activity_event_tenant_action
    ON tenant_activity_event (tenant_id, action, created_at DESC);
