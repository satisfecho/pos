-- Migration: course pacing hold/fire (#511)
-- Description: Opt-in KDS course pacing: tenant flag, product course, order-item course + held.
-- Date: 2026-12-05

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS course_pacing_enabled BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN tenant.course_pacing_enabled IS
    'When true, later courses (product.course > 1) start held on KDS until fired (#511)';

ALTER TABLE product
    ADD COLUMN IF NOT EXISTS course SMALLINT NOT NULL DEFAULT 1;

COMMENT ON COLUMN product.course IS
    'Serving course 1-9 for KDS pacing; 1 = first course (default)';

ALTER TABLE orderitem
    ADD COLUMN IF NOT EXISTS course SMALLINT NOT NULL DEFAULT 1;

ALTER TABLE orderitem
    ADD COLUMN IF NOT EXISTS held BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN orderitem.course IS
    'Snapshot of product course at order time (1-9)';

COMMENT ON COLUMN orderitem.held IS
    'When true, line is staged on KDS until fire (#511)';
