-- Host-stand multi-day calendar (#579): optional preferred date for waitlist entries.
-- NULL = same-day walk-in queue (current behaviour). Set date = appear on that calendar day.
ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS preferred_date DATE;

CREATE INDEX IF NOT EXISTS ix_waiting_list_entry_tenant_preferred_date
    ON waiting_list_entry (tenant_id, preferred_date);
