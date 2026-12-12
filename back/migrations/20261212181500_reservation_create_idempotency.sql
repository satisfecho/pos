-- Reservation create idempotency ledger (#572): tenant-scoped Idempotency-Key → reservation_id.

CREATE TABLE IF NOT EXISTS reservation_create_idempotency (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id),
    idempotency_key VARCHAR(64) NOT NULL,
    reservation_id INTEGER NOT NULL REFERENCES reservation(id) ON DELETE CASCADE,
    request_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_reservation_create_idempotency_tenant_key UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS ix_reservation_create_idempotency_tenant_id
    ON reservation_create_idempotency(tenant_id);

CREATE INDEX IF NOT EXISTS ix_reservation_create_idempotency_reservation_id
    ON reservation_create_idempotency(reservation_id);

CREATE INDEX IF NOT EXISTS ix_reservation_create_idempotency_key
    ON reservation_create_idempotency(idempotency_key);
