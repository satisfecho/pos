---
## Closing summary (TOP)

- **What happened:** Pre-cuenta / guest-bill print needed a clear non-fiscal disclaimer («Documento no válido como factura») without mixing it into VeriFactu / Factura output.
- **What was done:** Added tenant setting `precuenta_print_disclaimer_mode` (`auto`/`on`/`off`), browser + ESC/POS disclaimer on non-fiscal paths only, Settings → Printing control, migration, and pytest coverage.
- **What was tested:** Tester PASS on amvara3 - browser non-fiscal vs fiscal, ESC/POS receipt vs kitchen, settings persistence, Spanish phrasing; `tests/test_print_jobs.py` 9 passed.
- **Why closed:** All pass/fail criteria met; no product gaps in scope.
- **Closed at (UTC):** 2026-11-30 16:46
---

# Pre-cuenta print disclaimer (Documento no valido como factura)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/475
- **475**

## Status
- **CLOSED** - tester overall PASS (2026-11-30)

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

## Test report

1. **Date/time (UTC):** start 2026-11-30T16:28:43Z; end 2026-11-30T16:45:07Z. Log window ~16:28-16:45 UTC.
2. **Environment:** amvara3 shared dev - `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay already running); `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `097a0a145`. Puppeteer via `pos-node-chrome:local` (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium`). Migration `20261130153356_tenant_precuenta_print_disclaimer.sql` applied.
3. **What was tested:** Criteria 1-5 from Testing instructions (browser non-fiscal vs fiscal disclaimer, ESC/POS receipt vs kitchen, Settings persistence, Spanish i18n string).
4. **Results:**
   - Non-fiscal browser print shows disclaimer when mode `on`: **PASS** - Puppeteer captured print HTML with `data-testid="precuenta-print-disclaimer"` / disclaimer text; no `fiscal-verifactu` block (order #254, `fiscal_mode=off`).
   - Fiscal VeriFactu print omits pre-cuenta disclaimer: **PASS** - order #97 with alta; print HTML `len=8729`, `hasDisc=false`, `fiscal-verifactu` present.
   - ESC/POS receipt includes Spanish disclaimer; kitchen omits: **PASS** - live POST `/print-jobs` receipt with mode `on` / `auto`+ES: `plain_text` ends with `Documento no válido como factura`, payload `precuenta_disclaimer` set; kitchen payload has no disclaimer key/phrase. Mode `off` omits both. Pytest `tests/test_print_jobs.py`: **9 passed**.
   - Settings Printing select persists `auto|on|off`: **PASS** - UI `[data-testid="precuenta-disclaimer-mode"]` set to `on`, reload still `on`; API PUT/GET roundtrip; invalid `maybe` -> **400**.
   - Spanish legal phrasing in i18n / print: **PASS** - `es.json` `ORDERS.PRECUENTA_DISCLAIMER` = `Documento no válido como factura`; ESC/POS uses that string for ES; browser non-fiscal showed disclaimer block (en UI locale used in session; ES source verified in locale file + ESC/POS).
5. **Overall:** **PASS**
6. **Product owner feedback:** Pre-cuenta disclaimer behaves correctly for ES/`on` on guest bills and receipts, stays off kitchen tickets and VeriFactu browser prints, and the Settings control is clear and sticky. Ready to close; no product gaps found in this scope.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings?section=printing
   4. http://127.0.0.1:14202/settings?section=printing#printing
   5. http://127.0.0.1:14202/staff/orders
   6. http://127.0.0.1:14202/ (curl 200) / http://127.0.0.1:14202/api/health (200)
8. **Relevant log excerpts:**
   - Pytest: `9 passed, 2 warnings in 5.23s` (`tests/test_print_jobs.py`).
   - Front: later rebuilds `Application bundle generation complete` (transient unrelated TS errors for `post_visit_thank_you_email_enabled` around 16:23 UTC recovered before this test window).
   - Back: `PUT /tenant/settings` 200; `GET /print-jobs/status` 200 during UI session; no 500/traceback tied to disclaimer.
