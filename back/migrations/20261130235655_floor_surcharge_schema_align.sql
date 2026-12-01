-- Align types / constraints and drop orphan columns from incomplete earlier WIP (#482).

ALTER TABLE floor ALTER COLUMN surcharge_percent TYPE INTEGER USING ROUND(COALESCE(surcharge_percent, 0))::INTEGER;
ALTER TABLE floor ALTER COLUMN surcharge_percent SET DEFAULT 0;
ALTER TABLE floor ALTER COLUMN surcharge_percent SET NOT NULL;
UPDATE floor SET surcharge_percent = LEAST(100, GREATEST(0, COALESCE(surcharge_percent, 0)));

ALTER TABLE "order" ALTER COLUMN floor_surcharge_cents TYPE INTEGER USING COALESCE(floor_surcharge_cents, 0)::INTEGER;
ALTER TABLE "order" ALTER COLUMN floor_surcharge_cents SET DEFAULT 0;
ALTER TABLE "order" ALTER COLUMN floor_surcharge_cents SET NOT NULL;
UPDATE "order" SET floor_surcharge_cents = 0 WHERE floor_surcharge_cents IS NULL;

ALTER TABLE "order" ALTER COLUMN floor_surcharge_percent TYPE INTEGER USING ROUND(COALESCE(floor_surcharge_percent, 0))::INTEGER;
ALTER TABLE "order" ALTER COLUMN floor_surcharge_percent SET DEFAULT 0;
ALTER TABLE "order" ALTER COLUMN floor_surcharge_percent SET NOT NULL;
UPDATE "order" SET floor_surcharge_percent = LEAST(100, GREATEST(0, COALESCE(floor_surcharge_percent, 0)));

ALTER TABLE "order" DROP COLUMN IF EXISTS surcharge_cents;
ALTER TABLE "order" DROP COLUMN IF EXISTS surcharge_percent_applied;
