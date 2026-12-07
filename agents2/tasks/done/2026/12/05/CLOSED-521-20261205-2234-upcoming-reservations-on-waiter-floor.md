---
## Closing summary (TOP)

- **What happened:** Waiter floor needed today's upcoming reservations in the service view so staff can prepare and seat without leaving `/waiter`.
- **What was done:** Side panel lists booked reservations in a 4h window (+60m late) with time, guest, party, table, and soon/due/late; row select highlights the table; Seat uses existing APIs then opens staff orders; i18n and docs updated.
- **What was tested:** Retest PASS on amvara3 - panel, urgency rows, highlight, Seat (`PUT .../seat` 200), table tap, no setup chrome, `test-waiter-floor.mjs` exit 0, front build healthy.
- **Why closed:** All pass/fail criteria met after coder re-implementation and tester retest.
- **Closed at (UTC):** 2026-12-06 01:15
---

# Upcoming reservations on Waiter floor

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/521
- **521**
- **Parent epic:** https://github.com/satisfecho/pos/issues/519
- **Depends / landed with:** Waiter floor MVP surface `#520` (`/waiter`)

## Status
**TESTING → CLOSED** (retest PASS after coder re-implementation). Upcoming reservations panel verified on `/waiter`.

## Problem / goal
On the Waiter floor, show **today's upcoming reservations** so staff can prepare and seat without leaving the service view. Parent epic #519; design: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Add a side or bottom panel on Waiter floor listing next reservations (configurable window, e.g. next 2-4 hours plus late).
- Each row: time, guest name, party size, assigned table if any, status hint (soon / due / late); tenant timezone + i18n.
- Optional: selecting a row highlights the reserved table on the plan when assigned.
- Seat / open table from a due reservation using existing reservation/table APIs where possible (no separate admin screen).
- Out of scope: full waitlist product, SMS paging, multi-day calendar editing.
- Smoke with demo reservations; docs + CHANGELOG; work on **development**.

## Implementation notes
- Route `/waiter` (`WaiterFloorComponent`): read-only floor + side panel `data-testid="waiter-floor-reservations"`.
- Window default: next **4 hours** + **60 minutes** late grace (`RESERVATION_WINDOW_HOURS` / `RESERVATION_LATE_MINUTES` in component); tenant timezone from `getTenantSettings()`.
- Urgency: late (< now), due (within 15 min), soon (rest of window).
- Select row → highlight table (and switch floor if needed). Seat (when `table_id` + `reservation:write`) → `PUT .../seat` then `/staff/orders`.
- Loads today's `booked` via `getReservations({ date, status: 'booked' })`; refreshes on poll + reservation WebSocket.
- i18n: `WAITER_FLOOR.RESERVATIONS_*` / `URGENCY_*` / `PARTY_SIZE` / `TABLE_*` / `SEATING` in all locales.
- Docs: `docs/0116-waiter-floor-design.md`, `docs/testing.md`; CHANGELOG Unreleased.
- Smoke: `npm run test:waiter-floor` (asserts panel presence).

## Testing instructions

### What to verify
1. `/waiter` shows side panel Upcoming reservations (`data-testid="waiter-floor-reservations"`).
2. With at least one **booked** reservation today in the next 4h (or up to 60m late) in tenant TZ: row shows time, name, party, table, soon/due/late.
3. Select row → assigned table highlighted on the plan (`data-highlighted="true"`); floor switches if needed.
4. If reservation has a table and user has `reservation:write`: **Seat** seats via API and navigates to `/staff/orders`.
5. Tap a table → `/staff/orders` with `focusOrder` or `focusTableId` (may settle to `?table=`).
6. No QR / Add Table / Save Layout / shape palette on `/waiter`.
7. Smoke script PASS; front logs clean (no TS/NG errors).

### How to test
1. App up (amvara3): `http://127.0.0.1:14202`. Login as owner/admin (tenant 1).
2. Open `/waiter`: plan + **Upcoming reservations** panel visible (empty or list).
3. Optional: ensure a booked reservation today in window (Reservations admin or demo seed), then refresh Waiter floor.
4. Smoke:
   ```bash
   BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-waiter-floor.mjs
   ```
5. Front logs: `docker logs --since 10m pos-front` - no Angular compile errors.

### Pass/fail criteria
- **PASS:** Panel present; smoke exit 0; seat/highlight work when data available; no setup chrome; no front compile errors.
- **FAIL:** Missing `waiter-floor-reservations`, smoke fail, seat broken when table assigned, or TS/NG build errors.

## Prior test report (FAIL - superseded)

1. **Date/time (UTC):** start 2026-12-06T01:05:07Z, end 2026-12-06T01:06:20Z. Log window ~01:05-01:06Z.
2. **Overall:** **FAIL** - panel missing at that time; coder re-implemented afterward. Full FAIL detail retained in git history / superseded below.

## Test report

1. **Date/time (UTC):** start 2026-12-06T01:13:14Z, end 2026-12-06T01:15:05Z. Log window ~01:13-01:15Z.
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`), `BASE_URL=http://127.0.0.1:14202`, branch `development`, Chromium `/usr/bin/chromium-browser`, `HEADLESS=1`.
3. **What was tested:** Testing instructions for #521 (upcoming reservations panel, row urgency, select/highlight, Seat API, table tap, no setup chrome, smoke, front logs). Seeded three booked rows in-window via DB (API create blocked by opening hours at 02:14 CET).
4. **Results:**
   - App up / login / open `/waiter`: **PASS** - HTTP 200; `waiter-floor-root` present.
   - Side panel Upcoming reservations (`data-testid="waiter-floor-reservations"`): **PASS** - panel + window hint; empty state then list when data present.
   - Reservation rows (time/name/party/table/soon|due|late): **PASS** - e.g. `01:44 LATE Waiter Late Guest 3 guests T08`, `02:24 DUE … T07`, `03:44 SOON … T02` with Seat buttons.
   - Select row → `data-highlighted="true"` on assigned table: **PASS** - selected Late row highlighted `waiter-floor-table-8` (T08).
   - Seat via API then `/staff/orders`: **PASS** - `PUT /api/reservations/74/seat` 200; navigated to `http://127.0.0.1:14202/staff/orders?table=2`.
   - Tap table → `/staff/orders` with focus params: **PASS** - smoke opened `.../staff/orders?focusOrder=445&table=11`.
   - No QR / Add Table / Save Layout / shape palette: **PASS** - smoke forbidden checks clean.
   - `test-waiter-floor.mjs`: **PASS** - exit 0 twice (`reservations panel` asserted).
   - Front logs (no TS/NG build fail): **PASS** - mid-edit TS2339 noise at ~01:11Z; successive `Application bundle generation complete` from 01:12:05Z onward; live UI healthy during test.
   - Contrast (urgency chips / panel text): **PASS** - dark text on light surfaces (`#111827`/`#374151`/`#991b1b` on light fills); left urgency borders only.
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiters can now see today's upcoming bookings beside the floor, spot late/due/soon at a glance, highlight the reserved table, and seat into staff orders without leaving the service view. Ready for closing archive on #521 (parent epic #519 may stay open for remaining floor work).
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/waiter
   4. http://127.0.0.1:14202/staff/orders?table=2
   5. http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11
8. **Relevant log excerpts:** Smoke: `PASS: Waiter floor read-only + reservations panel; tap opened staff orders with { focusOrder: '445', … tableId: '11' }`. Seat: `PUT /reservations/74/seat` status=200 then navigate `/staff/orders?table=2`. Front: `Application bundle generation complete` (01:12:05Z+); no failed bundle during verification window.
