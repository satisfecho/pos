-- Print protocol for LAN agent: escpos (thermal) vs plain (office printers like HP ENVY).

ALTER TABLE tenant
    ADD COLUMN IF NOT EXISTS thermal_print_protocol VARCHAR(16) NOT NULL DEFAULT 'escpos';

COMMENT ON COLUMN tenant.thermal_print_protocol IS
    'LAN agent output: escpos = thermal ESC/POS; plain = ASCII text for office/raw printers.';
