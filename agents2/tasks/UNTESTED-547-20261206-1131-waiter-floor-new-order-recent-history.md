# Waiter floor table detail: New order CTA + recent order history

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/547
- **547**

## Status
Implemented on `development`. Ready for tester.

## Problem / goal
On `/waiter`, when a table is selected and there is **no open order**, staff need a primary **New order** action without leaving the floor. Also show **recent order history** for that table (default last **5** rows), with a **tenant setting** for how many rows to show (clamp e.g. 0-20; 0 hides history).

Part of Waiter floor hub (epic #519). Docs: `docs/0116-waiter-floor-design.md`, `docs/testing.md`.

## What shipped
- Empty open-order state: primary **New order** (`data-testid="waiter-floor-new-order"`) opens the existing staff-menu create flow in a **new tab** (same as Tables / Orders) so `/waiter` stays open.
- **Recent orders** block (`data-testid="waiter-floor-recent-orders"`): newest first; time, status, amount, short line summary; tap → `/staff/orders?focusOrder=&table=`.
- Tenant setting `waiter_floor_recent_orders_limit` (migration + Settings → Navigation UI); default **5**; clamp **0-20**; **0** hides history.
- Docs: `docs/0116-waiter-floor-design.md`, `docs/testing.md`. i18n for all locales.
- Backend helper + pytest: `back/app/waiter_floor_settings.py`, `back/tests/test_waiter_floor_recent_orders_limit.py`.

## Testing instructions
1. Ensure stack is up (amvara3: `http://127.0.0.1:14202` or local HAProxy port). Apply migrations if needed: `docker compose exec back python -m app.migrate`.
2. Backend unit: `docker compose exec back python3 -m pytest tests/test_waiter_floor_recent_orders_limit.py -q` (expect pass).
3. Smoke: `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-waiter-floor.mjs` (or `npm run test:waiter-floor --prefix front`). Expect **Free-table New order CTA OK (#547)** (or New order on empty table) and overall **PASS**.
4. Manual UI:
   - Login as owner/admin (tenant 1). Open `/waiter`. Select a **free** table (no open order). Confirm **New order** button and **Recent orders** section.
   - Click **New order**: staff menu opens in a new tab; Waiter floor stays on `/waiter`.
   - Settings → Navigation UI: set recent orders limit to `0`, save, reload `/waiter`, select a table: history block hidden. Set back to `5`.
   - With history visible and past orders for that table: tap a history row → lands on `/staff/orders` focused on that order.
5. Docs gate: skim `docs/0116-waiter-floor-design.md` (#547 New order + recent history) and `docs/testing.md` waiter-floor row.

## Out of scope (unchanged)
- Full CRM/customer history.
- Changing paid-order audit rules.
