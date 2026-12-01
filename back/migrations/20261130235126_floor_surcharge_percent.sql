-- Per-floor percentage surcharge (e.g. terrace / terrasse). Default 0 = off.
ALTER TABLE floor ADD COLUMN IF NOT EXISTS surcharge_percent INTEGER NOT NULL DEFAULT 0;

COMMENT ON COLUMN floor.surcharge_percent IS
  'Optional surcharge percent (0-100) applied to table orders on this floor; 0 = off.';

-- Snapshot on the order when marked paid (live compute while unpaid).
ALTER TABLE "order" ADD COLUMN IF NOT EXISTS floor_surcharge_cents INTEGER NOT NULL DEFAULT 0;
ALTER TABLE "order" ADD COLUMN IF NOT EXISTS floor_surcharge_percent INTEGER NOT NULL DEFAULT 0;

COMMENT ON COLUMN "order".floor_surcharge_cents IS
  'Floor surcharge amount in cents snapshotted at mark-paid; 0 while unpaid or when floor has none.';
COMMENT ON COLUMN "order".floor_surcharge_percent IS
  'Floor surcharge percent snapshotted at mark-paid (0 when none).';
