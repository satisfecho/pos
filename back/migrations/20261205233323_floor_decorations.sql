-- Migration: floor decorations (walls, plants) JSON on floor (#524)
-- Description: Persist non-table décor on each floor for layout + waiter views
-- Date: 2026-12-05

ALTER TABLE floor
ADD COLUMN IF NOT EXISTS decorations JSONB NOT NULL DEFAULT '[]'::jsonb;
