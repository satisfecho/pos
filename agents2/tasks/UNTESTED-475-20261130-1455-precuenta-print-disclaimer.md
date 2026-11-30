# Pre-cuenta print disclaimer (Documento no valido como factura)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/475
- **475**

## Status
- **UNTESTED** - implementation on development; ready for tester

## Problem / goal
When printing a pre-cuenta / guest bill (non-fiscal path), show a clear disclaimer that the document is not a valid invoice (Spanish: "Documento no valido como factura"), with i18n equivalents. Keep fiscal Factura / VeriFactu print distinct. Prefer a Settings toggle if markets must hide it (default on for Country ISO `ES`, or always on for pre-cuenta).

## High-level instructions for coder
- Locate pre-cuenta / guest-bill browser print and ESC/POS receipt templates; add disclaimer only on the non-fiscal path.
- Add i18n keys (`en` source + all locale files); Spanish uses the legal phrasing from the issue.
- Do not mix this copy with fiscal verification text (VeriFactu / Factura).
- Prefer a Settings toggle if behaviour can vary by market; default sensible for ES.
- Note behaviour under printing / orders docs (`docs/0070-hardware-printing.md`; keep Factura docs separate: `docs/0017`, `docs/0018`).
- Add a light smoke or unit check that the print template includes the disclaimer string.
- Work on **`development`**.

## Implementation notes (coder)
- Tenant setting `precuenta_print_disclaimer_mode`: `auto` (default; on when `country_code` or `fiscal_country` is `ES`) | `on` | `off`.
- Browser: `orders.component.ts` `printInvoice` adds disclaimer block when no `fiscalMeta` and setting says show (`data-testid="precuenta-print-disclaimer"`).
- ESC/POS: `print_service._build_order_payload` appends disclaimer to receipt `plain_text` (not kitchen); payload key `precuenta_disclaimer`.
- Settings UI: Settings → Printing select (`data-testid="precuenta-disclaimer-mode"`).
- Migration: `back/migrations/20261130153356_tenant_precuenta_print_disclaimer.sql`.
- Pytest: `tests/test_print_jobs.py` (helpers, receipt includes/omits, settings roundtrip).

## Testing instructions

### What to verify
1. Non-fiscal guest bill / invoice browser print shows the disclaimer when mode is `on`, or `auto` with country `ES`.
2. Fiscal VeriFactu print (with fiscal alta) does **not** show the pre-cuenta disclaimer (only fiscal verification block).
3. ESC/POS receipt job `plain_text` includes «Documento no válido como factura» for ES/`on`; kitchen jobs do not.
4. Settings → Printing can switch `auto` / `on` / `off` and persists via PUT `/tenant/settings`.
5. Spanish UI locale shows the legal phrasing; other locales show their i18n equivalent on browser print.

### How to test
```bash
# Backend unit / API
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
  python3 -m pytest tests/test_print_jobs.py -q --tb=short

# App reachable (amvara3 / shared dev)
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/

# Manual UI (owner/admin):
# 1. Settings → Printing → set disclaimer to On; save.
# 2. Orders → Print invoice on an order without issuing fiscal Factura → print window should show
#    data-testid=precuenta-print-disclaimer / ORDERS.PRECUENTA_DISCLAIMER text.
# 3. With fiscal VeriFactu alta present, print Factura → disclaimer absent; fiscal block present.
# 4. Optional: POST /print-jobs job_type=receipt for an ES tenant and inspect payload.plain_text.
```

### Pass/fail criteria
- **Pass:** Pytest `tests/test_print_jobs.py` all green; browser non-fiscal print shows disclaimer when enabled; fiscal path omits it; kitchen tickets omit it; setting persists.
- **Fail:** Disclaimer missing on enabled non-fiscal path, appears on fiscal VeriFactu block, appears on kitchen tickets, or settings reject valid `auto|on|off`.
