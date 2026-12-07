-- Waiting list: optional email + notify channel prefs; phone optional when email present (#551)
ALTER TABLE waiting_list_entry
    ALTER COLUMN customer_phone DROP NOT NULL;

ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS customer_email VARCHAR(320);

ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS notify_whatsapp BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE waiting_list_entry
    ADD COLUMN IF NOT EXISTS notify_email BOOLEAN NOT NULL DEFAULT FALSE;
