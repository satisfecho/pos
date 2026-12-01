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
