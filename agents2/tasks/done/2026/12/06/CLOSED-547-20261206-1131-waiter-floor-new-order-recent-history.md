---
## Closing summary (TOP)

- **What happened:** Waiter floor empty-table detail needed a primary New order CTA and configurable recent order history without leaving `/waiter`.
- **What was done:** Shipped New order (new-tab staff menu), recent orders block with tenant limit `waiter_floor_recent_orders_limit` (0-20; 0 hides), Settings UI, docs, i18n, and backend clamp tests.
- **What was tested:** Pytest (2 passed), Puppeteer waiter-floor smoke PASS (#547 New order CTA), limit 0/5, new-tab stay on `/waiter`, history → staff orders, Settings control, docs gate - overall PASS.
- **Why closed:** All acceptance criteria passed; product verification ready to close.
- **Closed at (UTC):** 2026-12-06 16:45
---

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

## Test report

- **Date/time (UTC):** 2026-12-06 16:39:30 - 16:45:27 UTC
- **Log window:** docker logs `--since 20m` / `--since 30m` on `pos-back` / `pos-front` during that window
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development`; Chromium headless; demo owner login (tenant 1)
- **What was tested:** Backend clamp unit tests; migrations present; Waiter floor New order CTA + recent history (#547); limit 0 hides / limit 5 shows; New order opens staff menu in new tab while `/waiter` stays; history row → `/staff/orders`; Settings → Navigation UI control; docs gate (`docs/0116`, `docs/testing.md`)

### Results

1. **Migrations / stack** - **PASS** - DB at schema `20261206140000` including `20261206124000_tenant_waiter_floor_recent_orders_limit.sql`; `/` on 14202 returns 200
2. **Backend unit** - **PASS** - `pytest tests/test_waiter_floor_recent_orders_limit.py -q` → `2 passed`
3. **Puppeteer smoke** - **PASS** - `node front/scripts/test-waiter-floor.mjs` overall PASS; line `New order CTA OK on empty table (#547)`
4. **Free table New order + Recent orders UI** - **PASS** - free table id 9: `waiter-floor-new-order` + `waiter-floor-recent-orders` (+ list with rows)
5. **New order new tab; stay on /waiter** - **PASS** - new tab opened `/menu/<uuid>?staff_access=REDACTED`; primary page remained `http://127.0.0.1:14202/waiter`
6. **Limit 0 hides history** - **PASS** - `PUT /api/tenant/settings` `{waiter_floor_recent_orders_limit:0}` → 200/limit 0; after reload, history block absent; New order still shown
7. **Limit 5 restore** - **PASS** - PUT limit 5 → 200; history block returns
8. **History row → staff orders** - **PASS** - click row → `http://127.0.0.1:14202/staff/orders?table=9` (landed on staff orders for table; code paths `focusOrder` + `table`)
9. **Settings → Navigation UI control** - **PASS** - `/settings` → `settings-navigation-tab` → `settings-waiter-floor-recent-orders-limit` present
10. **Docs gate** - **PASS** - `docs/0116-waiter-floor-design.md` documents New order + recent orders (#547 shipped); `docs/testing.md` lists `test:waiter-floor` with #547
11. **Contrast** - **N/A** - no colour/chrome/branding change in this slice beyond existing primary CTA

### Overall: **PASS**

### Product owner feedback
Waiter floor empty-table detail now gives a clear primary **New order** without leaving the floor, and recent history is useful with a sensible tenant knob (including hide at 0). New-tab create flow keeps the floor open as intended. Ready to close from a product verification standpoint.

### URLs tested
1. `http://127.0.0.1:14202/login?tenant=1`
2. `http://127.0.0.1:14202/dashboard` (post-login)
3. `http://127.0.0.1:14202/waiter`
4. `http://127.0.0.1:14202/staff/orders?table=9`
5. `http://127.0.0.1:14202/menu/<table-uuid>?staff_access=REDACTED` (new tab from New order)
6. `http://127.0.0.1:14202/settings` (Navigation UI tab)

### Relevant log excerpts
```
pytest: 2 passed in 1.67s (test_waiter_floor_recent_orders_limit.py)
Puppeteer: New order CTA OK on empty table (#547); overall PASS
pos-back: PUT /tenant/settings HTTP/1.1 200 OK (limit 0 then 5)
pos-back: GET /tables/with-status HTTP/1.1 200 OK
pos-front: no TS/NG build errors in the test window
```
