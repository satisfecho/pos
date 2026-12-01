-- Optional per-floor percentage surcharge (e.g. terrace / terrasse). Default 0 = off (#482).
ALTER TABLE floor ADD COLUMN IF NOT EXISTS surcharge_percent INTEGER NOT NULL DEFAULT 0;

COMMENT ON COLUMN floor.surcharge_percent IS 'Percent surcharge (0-100) applied to table orders on this floor; 0 = off.';

-- Snapshot of floor surcharge at settlement (0 while unpaid = compute live from floor when unpaid).
ALTER TABLE "order" ADD COLUMN IF NOT EXISTS floor_surcharge_cents INTEGER NOT NULL DEFAULT 0;
ALTER TABLE "order" ADD COLUMN IF NOT EXISTS floor_surcharge_percent INTEGER NOT NULL DEFAULT 0;

COMMENT ON COLUMN "order".floor_surcharge_cents IS 'Floor/terrace surcharge cents snapshotted when paid; 0 while unpaid uses live floor %.';
COMMENT ON COLUMN "order".floor_surcharge_percent IS 'Floor surcharge percent snapshotted when paid (audit); 0 while unpaid.';

UPDATE floor SET surcharge_percent = 0 WHERE surcharge_percent IS NULL OR surcharge_percent < 0;
UPDATE floor SET surcharge_percent = 100 WHERE surcharge_percent > 100;
UPDATE "order" SET floor_surcharge_cents = 0 WHERE floor_surcharge_cents IS NULL;
UPDATE "order" SET floor_surcharge_percent = 0 WHERE floor_surcharge_percent IS NULL;
