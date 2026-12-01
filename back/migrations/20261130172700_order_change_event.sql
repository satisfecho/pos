-- Migration 20261130172700: Order change audit log (#473)
-- Description: Append-only order_change_event for pay / unmark / delete / item edits
-- Date: 2026-11-30 17:27:00

CREATE TABLE IF NOT EXISTS order_change_event (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id) ON DELETE CASCADE,
    order_id INTEGER NOT NULL REFERENCES "order"(id) ON DELETE CASCADE,
    actor_user_id INTEGER REFERENCES "user"(id) ON DELETE SET NULL,
    action VARCHAR(64) NOT NULL,
    summary VARCHAR(500) NOT NULL DEFAULT '',
    payload JSONB,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_change_event_tenant_created
    ON order_change_event (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_change_event_order_created
    ON order_change_event (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_change_event_tenant_order
    ON order_change_event (tenant_id, order_id);
