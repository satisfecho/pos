-- Warehouse transfers + WMS pick list support (#588)
-- Same-tenant stock moves: draft → ship → receive.
-- Tenant setting inventory_allow_negative_stock (default false) gates oversell on ship/adjust.

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS inventory_allow_negative_stock BOOLEAN NOT NULL DEFAULT false;

COMMENT ON COLUMN tenant.inventory_allow_negative_stock IS
    'When false (default), warehouse ship/adjust cannot drive location qty below zero (#588)';

CREATE TABLE IF NOT EXISTS warehouse_transfer (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenant(id),
    transfer_number VARCHAR NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'draft',
    from_warehouse_id INTEGER NOT NULL REFERENCES warehouse(id),
    to_warehouse_id INTEGER NOT NULL REFERENCES warehouse(id),
    notes TEXT,
    created_by_id INTEGER NOT NULL REFERENCES "user"(id),
    shipped_at TIMESTAMP WITH TIME ZONE,
    received_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_warehouse_transfer_number_tenant UNIQUE (tenant_id, transfer_number),
    CONSTRAINT ck_warehouse_transfer_distinct_warehouses
        CHECK (from_warehouse_id <> to_warehouse_id)
);

CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_tenant_id
    ON warehouse_transfer(tenant_id);
CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_tenant_status
    ON warehouse_transfer(tenant_id, status);
CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_from_warehouse
    ON warehouse_transfer(from_warehouse_id);
CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_to_warehouse
    ON warehouse_transfer(to_warehouse_id);

CREATE TABLE IF NOT EXISTS warehouse_transfer_item (
    id SERIAL PRIMARY KEY,
    transfer_id INTEGER NOT NULL REFERENCES warehouse_transfer(id) ON DELETE CASCADE,
    inventory_item_id INTEGER NOT NULL REFERENCES inventory_item(id),
    quantity NUMERIC(12, 4) NOT NULL,
    unit VARCHAR NOT NULL,
    quantity_picked NUMERIC(12, 4) NOT NULL DEFAULT 0,
    CONSTRAINT uq_warehouse_transfer_item UNIQUE (transfer_id, inventory_item_id)
);

CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_item_transfer
    ON warehouse_transfer_item(transfer_id);
CREATE INDEX IF NOT EXISTS ix_warehouse_transfer_item_inventory
    ON warehouse_transfer_item(inventory_item_id);
