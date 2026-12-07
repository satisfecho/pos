-- Waiting list Seat binds a table (#561)
ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS table_id INTEGER REFERENCES "table"(id) ON DELETE SET NULL;

ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS seated_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS ix_waiting_list_entry_tenant_table_id
    ON waiting_list_entry (tenant_id, table_id);
