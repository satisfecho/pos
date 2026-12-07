---
## Closing summary (TOP)

- **What happened:** Issue #524 asked for non-table floor décor (walls and plants) so owners can match the room layout and staff can orient on the canvas and Waiter floor.
- **What was done:** Added tenant-scoped `floor.decorations` JSONB with wall/plant types, edit palette (place/move/resize/rotate/delete) on Tables canvas, read-only décor on Waiter floor, docs/i18n/CHANGELOG, and API + Puppeteer tests.
- **What was tested:** Migration applied; pytest `test_floor_decorations.py` 4 passed; `test:floor-decorations` and `test:waiter-floor` PASS on amvara3 (`127.0.0.1:14202`); overall PASS.
- **Why closed:** All acceptance criteria passed; décor persists and does not act as seats/orders/QR.
- **Closed at (UTC):** 2026-12-06 01:25
---

# Floor layout decorations - walls and plants

## Status
- **CLOSED** - verification PASS (2026-12-06T01:24:38Z UTC)
- **Issue:** https://github.com/satisfecho/pos/issues/524

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/524
- **524**

## Problem / goal
Owners editing a floor layout need non-table décor (**walls**, **plants**) so the plan matches the room and staff can orient on the canvas and Waiter floor. Decorations are visual only: not seats, not orderable, no PIN/QR/orders.

Related: Waiter floor epic #519; existing floor canvas table palette.

## High-level instructions for coder
- Add a second class of **floor decorations** (obstacles/décor) on the layout canvas: at least **wall** (segment or thick rectangle) and **plant** (compact icon/shape).
- Palette on floor layout edit: place, move, resize, rotate if tables already support rotation; delete.
- Persist per floor with the simplest tenant-scoped schema (new model or JSON décor list on floor).
- Show decorations on Waiter floor / read-only service views without edit handles; do not count as vacant seats or join targets.
- i18n for new UI strings; smoke that decorations survive reload and cannot open orders/QR.
- Update docs + CHANGELOG; work on **development**.
- Out of scope: full CAD/import, photo floor backgrounds, bookable/joinable décor.

## What was implemented
- `floor.decorations` JSONB column + `PUT /floors/{id}` validation (`wall`|`plant`, max 80).
- Tables canvas: décor palette, place/move/resize (width/height)/rotate 15°/delete; autosave with layout.
- Waiter floor: read-only décor behind tables (`pointer-events: none`).
- Docs: `docs/0118-floor-decorations.md`; CHANGELOG; i18n all locales.
- Tests: `back/tests/test_floor_decorations.py`; `npm run test:floor-decorations`.

## Testing instructions

1. **Migrate:** ensure `back/migrations/20261205233323_floor_decorations.sql` applied (`docker compose exec back python -m app.migrate --check`).
2. **API unit:** `docker compose exec back python3 -m pytest tests/test_floor_decorations.py -q` (expect 4 passed).
3. **Smoke (preferred):** with app up and demo credentials in `.env`:
   ```bash
   BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:floor-decorations --prefix front
   ```
   Expect: API save wall+plant, décor on Tables canvas + Waiter floor, PASS.
4. **Manual (optional):**
   - Login as owner → `/tables/canvas` → **Add décor** → place Wall and Plant → drag, rotate, resize in panel → refresh → still present.
   - Confirm selecting décor does not open orders / no PIN/QR.
   - Open `/waiter` → décor visible, not tappable as tables.
5. **Regression:** `npm run test:waiter-floor --prefix front` still passes.

## Test report

1. **Date/time (UTC):** start 2026-12-06T01:23:51Z; end 2026-12-06T01:24:38Z. Log window: `docker logs --since 15m` around that interval.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on host amvara3; `BASE_URL=http://127.0.0.1:14202` (HAProxy); branch `development` @ `bc2e40bea`; Puppeteer via host Chromium (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`) and cursor-agent Node.
3. **What was tested:** migration `20261205233323_floor_decorations.sql`; API unit `tests/test_floor_decorations.py`; Puppeteer `test:floor-decorations` (API save wall+plant, canvas + waiter visibility); Puppeteer `test:waiter-floor` regression; brief contrast note for décor shapes (non-text).
4. **Results:**
   - Migrate check shows `20261205233323_floor_decorations.sql` applied; DB up to date (max schema `20261206003700`) - **PASS**
   - `pytest tests/test_floor_decorations.py -q` → `4 passed` in 2.29s - **PASS**
   - `test-floor-decorations.mjs` → API saved wall+plant on floor 3; survive reload; décor on Tables canvas + palette; décor on Waiter floor read-only; `PASS: floor decorations (#524)` - **PASS**
   - `test-waiter-floor.mjs` → `PASS: Waiter floor read-only + reservations panel` (tap opened staff orders) - **PASS**
   - Contrast: décor are visual shapes (`pointer-events: none` on waiter); no new chrome text/icon contrast regressions observed in smoke - **PASS** (N/A for WCAG text AA on wall/plant fills)
   - Front build: transient `WaiterFloorComponent` TS2339 failures at 01:11 UTC (unrelated WIP properties); recovered with `Application bundle generation complete` by 01:12-01:16; smokes ran successfully afterward - noted, not a #524 fail
5. **Overall:** **PASS**
6. **Product owner feedback:** Walls and plants persist on the floor, show on the edit canvas and on Waiter floor without acting like tables. Owners get orienting décor without PIN/QR/order side effects; regression on waiter floor stayed green.
7. **URLs tested:**
   1. http://127.0.0.1:14202/ (HTTP 200)
   2. http://127.0.0.1:14202/tables/canvas (via Puppeteer after login)
   3. http://127.0.0.1:14202/waiter (via Puppeteer; décor visible read-only)
   4. http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11 (waiter-floor regression tap target)
8. **Relevant log excerpts:**
   - pytest: `4 passed, 2 warnings in 2.29s`
   - floor-decorations: `PASS: floor decorations (#524)`
   - waiter-floor: `PASS: Waiter floor read-only + reservations panel`
   - front: last successful rebuild `Application bundle generation complete` at 2026-12-06T01:16:56.717Z after brief unrelated TS2339 blip at 01:11
