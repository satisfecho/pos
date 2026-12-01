-- Thermal paper size on tenant + agent LAN report for Settings → Printing.

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS thermal_paper_mm INTEGER NOT NULL DEFAULT 58;

COMMENT ON COLUMN tenant.thermal_paper_mm IS
    'ESC/POS receipt paper width in mm: 58 (32 cols) or 80 (48 cols).';

ALTER TABLE print_agent
    ADD COLUMN IF NOT EXISTS last_report JSONB NULL;

COMMENT ON COLUMN print_agent.last_report IS
    'Last heartbeat report from LAN agent (printer hosts, probe models, dry_run).';
