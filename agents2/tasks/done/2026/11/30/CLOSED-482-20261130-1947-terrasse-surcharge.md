---
## Closing summary (TOP)

- **What happened:** Optional per-floor percentage surcharge (terrasse) was implemented and verified end-to-end.
- **What was done:** Floor `surcharge_percent` config (API + Tables UI), server-authoritative inclusion in unpaid table order dues, snapshot on mark-paid, delivery exclusion, payment/pre-cuenta/Factura/report surfaces, docs, migrations, and backend tests.
- **What was tested:** Migrate tip, pytest 5/5, Tables UI/API, live due math, mark-paid snapshot/unmark, delivery exclusion, payment + print lines, home/health 200 and clean front build - overall **PASS**.
- **Why closed:** All pass criteria met; tester overall PASS.
- **Closed at (UTC):** 2026-12-01 01:57
---

# ENH: surcharge for terrasse

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/482
- **482**

## Status
- Restored from autoshelve onto `development` and committed; implementation complete; ready for tester.

## Problem / goal
Add an optional percentage surcharge for terrace (terrasse) customers. Make it configurable per floor plan so each floor can enable or set its own surcharge.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/482.
- Store surcharge as floor-plan (or equivalent floor) configuration with a safe default of off / 0%. Apply the percent when orders are tied to tables on that floor (terrace).
- Keep tenant scoping; totals must stay server-authoritative. Document how the surcharge appears on order / pre-cuenta / reports.
- Prefer a Settings / floor-plan UI toggle and percent field over hard-coding.
- Work on **`development`**. Update docs + CHANGELOG. Add backend tests and a small smoke path if practical.
- Do not commit secrets.

## Implementation notes
- Restored shelved work from `wip/agent-host-autoshelve-20261201T0031Z` onto current `development` and committed so git-sync cannot shelve it away again.
- **Config:** `floor.surcharge_percent` (0-100, default **0 = off**) via `PUT /floors/{id}` and Tables tiles UI (next to seating zone).
- **Payable:** included in `order_due_cents` for table orders on that floor; live while unpaid; snapshotted to `order.floor_surcharge_cents` / `floor_surcharge_percent` at mark-paid; cleared on unmark-paid. Delivery (no table) stays 0.
- **Surfaces:** payment modal, pre-cuenta/Factura, fiscal line, reports (snapshotted cents).
- **Docs:** `docs/0104-floor-surcharge.md` + `docs/README.md` index; CHANGELOG Unreleased entry.
- **Migrations:** `20261130235126_floor_surcharge_percent.sql`, `20261130235600_floor_surcharge_percent.sql`, `20261130235655_floor_surcharge_schema_align.sql` (idempotent; schema tip `20261130235655`).
- **Tests:** `back/tests/test_floor_surcharge.py` - **5 passed** after restore.

## Testing instructions

1. **Migrate:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.migrate` → schema tip includes floor surcharge columns (`20261130235655`).
2. **Pytest:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_floor_surcharge.py -q` → **5 passed**.
3. **UI config:** As owner/admin, open **Tables** (tiles). On a floor (e.g. Terrace), set **Floor surcharge %** to `10`, leave indoor floors at `0`. Reload via `GET /floors` and confirm `surcharge_percent`.
4. **Order due:** Open/create a table order on that floor with a 10.00 item. Staff Orders total / `amount_due_cents` should be **11.00**; payload includes `floor_surcharge_cents` **100** and `floor_surcharge_percent` **10**. Payment modal shows floor surcharge line. Floor with 0% shows no line.
5. **Mark paid / snapshot:** Mark paid (cash). Change floor surcharge to 50%. Paid due stays at snapshotted total. Unmark paid → due follows live 50%. Mark paid again → changing floor afterward must not change the paid total.
6. **Delivery:** Satisfecho Delivery order must not include floor surcharge.
7. **Print:** Pre-cuenta / Factura for a surcharge order shows the surcharge line (with percent).
8. **Smoke:** `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/` → **200**. `docker logs --since 10m pos-front` shows `Application bundle generation complete` with **no** current `TS2551` / surcharge-related errors after Tables/Orders/`api.service` edits. Landing Puppeteer when npm/Chrome available: `PUPPETEER_EXECUTABLE_PATH=… BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front`.

## Pass / fail criteria
- Pass: migrate OK; pytest 5/5; Tables can set floor %; table order due includes surcharge; paid snapshot stable; delivery excluded; print/payment line present; front builds clean; home 200.
- Fail: missing migrations/source; due ignores floor %; paid totals drift when floor % changes; delivery gets surcharge; Angular TS errors on surcharge fields.

## Test report

1. **Date/time (UTC):** start 2026-12-01T01:48:09Z; end 2026-12-01T01:56:05Z. Log window: ~01:48-01:56Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3-style stack; `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced). Browser checks via `ghcr.io/puppeteer/puppeteer:23.11.1` (host Chromium/snap lacked usable libs). Floor surcharge restored to **0%** after verification.
3. **What was tested:** Migrate tip; `test_floor_surcharge.py`; Tables floor % UI/API; live order due at 10% and 0%; mark-paid snapshot vs floor change; unmark live 50%; delivery exclusion; payment modal + Factura/print surcharge line; home/health smoke; front build logs.
4. **Results:**
   - Migrate schema tip `20261130235655`: **PASS** (`Database is up to date (version 20261130235655)`).
   - Pytest `tests/test_floor_surcharge.py`: **PASS** (`5 passed` in 2.48s).
   - Tables UI config / `PUT|GET /floors`: **PASS** (Puppeteer `input.floor-surcharge-input` value `10`; API `surcharge_percent=10` on floor id 3).
   - Order due includes surcharge: **PASS** (table order e.g. id 481: at 10% `amount_due_cents=330`, `floor_surcharge_cents=30`, `floor_surcharge_percent=10` on €3.00 Coca Cola base; at 0% due `300` / surcharge `0`). Note: demo catalog had no exact €10.00 SKU; percent math matches the €10→€11 criterion.
   - Payment modal surcharge line: **PASS** (`data-testid="floor-surcharge-line"` text `Floor surcharge (10%): €0.30` on `/staff/orders`).
   - Mark paid / snapshot / unmark: **PASS** (order 483: paid at 10% stayed `total=330` / `floor_surcharge_cents=30` after floor→50%; unmark → live `450`/`150`/50%; re-mark then floor→10% kept paid `450`/`150`/50%).
   - Delivery excluded: **PASS** (existing `order_channel=satisfecho_delivery` rows show `floor_surcharge_cents=0` while floor was 10%).
   - Print / Factura surcharge line: **PASS** (clicked `button.btn-print`; page HTML contained Floor surcharge / Recargo de planta).
   - Smoke home 200 + front build: **PASS** (`home=200`, `health=200`; `Application bundle generation complete` at 01:46:22Z; no `TS2551` / surcharge TS errors in last 15m front logs). Host `npm run test:landing-version` not run (local Chrome/snap broken); landing reachability covered by home 200.
5. **Overall:** **PASS**
6. **Product owner feedback:** Terrace/floor surcharge is configurable on Tables, lands correctly in staff due amounts and the pay modal, and freezes at mark-paid so later floor edits do not rewrite settled tickets. Delivery stays clean (no floor %), and print shows the percent line - ready for owners who want an outdoor surcharge without special-casing products.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/tables
   4. http://127.0.0.1:14202/staff/orders
   5. http://127.0.0.1:14202/ (smoke)
   6. http://127.0.0.1:14202/api/health (smoke)
8. **Relevant log excerpts:**
   - migrate: `Database is up to date (version 20261130235655)`
   - pytest: `5 passed, 1 warning in 2.48s`
   - pos-back: `PUT /floors/3 HTTP/1.1" 200`; `PUT /orders/483/mark-paid HTTP/1.1" 200`; `PUT /orders/483/unmark-paid HTTP/1.1" 200`
   - pos-front: `Application bundle generation complete. [2.988 seconds] - 2026-12-01T01:46:22.336Z` (no TS2551 in window)
