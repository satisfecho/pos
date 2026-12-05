# Upcoming reservations on Waiter floor

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/521
- **521**
- **Parent epic:** https://github.com/satisfecho/pos/issues/519
- **Depends / landed with:** Waiter floor MVP surface `#520` (`/waiter`)

## Status
Implemented on `development` (pending committer). Waiter floor MVP was missing from the tree despite an earlier agent comment on #520; restored `/waiter` and shipped the upcoming-reservations panel (#521) on that surface.

## Problem / goal
On the Waiter floor, show **today’s upcoming reservations** so staff can prepare and seat without leaving the service view. Parent epic #519; design: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Add a side or bottom panel on Waiter floor listing next reservations (configurable window, e.g. next 2-4 hours plus late).
- Each row: time, guest name, party size, assigned table if any, status hint (soon / due / late); tenant timezone + i18n.
- Optional: selecting a row highlights the reserved table on the plan when assigned.
- Seat / open table from a due reservation using existing reservation/table APIs where possible (no separate admin screen).
- Out of scope: full waitlist product, SMS paging, multi-day calendar editing.
- Smoke with demo reservations; docs + CHANGELOG; work on **development**.

## Implementation notes
- Route `/waiter` (`WaiterFloorComponent`): read-only floor + side panel `data-testid="waiter-floor-reservations"`.
- Window default: next **4 hours** + **60 minutes** late grace (`RESERVATION_WINDOW_HOURS` / `RESERVATION_LATE_MINUTES` in component); tenant timezone from settings.
- Urgency: late (&lt; now), due (within 15 min), soon (rest of window).
- Select row → highlight table (and switch floor if needed). Seat (when `table_id` + `reservation:write`) → `PUT .../seat` then `/staff/orders`.
- Also restored MVP wiring: nav, permissions `/waiter`, i18n `WAITER_FLOOR.*` / `NAV.WAITER_FLOOR`, status-first tiles QR gate for setup roles (#522 surface).
- Smoke: `npm run test:waiter-floor`.

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202`). Login as owner/admin (tenant 1).
2. Open `/waiter`: read-only plan; side panel **Upcoming reservations** visible (empty or list).
3. With at least one **booked** reservation today in the next 4h (or up to 60m late) in tenant TZ: row shows time, name, party, table, soon/due/late. Select row → assigned table highlighted on the plan.
4. If reservation has a table: **Seat** seats via API and navigates to `/staff/orders`.
5. Tap a table → `/staff/orders` with `focusOrder` or `focusTableId` (may settle to `?table=`).
6. Confirm no QR / Add Table / Save Layout / shape palette on `/waiter`.
7. Smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-waiter-floor.mjs` → PASS.
8. Front logs: no TS/NG errors (`docker logs --since 10m pos-front`).
