-- Waiting list soft-delete for staff Remove on /waiter (#558)
ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS deleted_by_user_id INTEGER REFERENCES "user"(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS ix_waiting_list_entry_tenant_deleted_at
    ON waiting_list_entry (tenant_id, deleted_at);
