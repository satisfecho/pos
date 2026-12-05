---
## Closing summary (TOP)

- **What happened:** Follow-up to #496 made dish-ready floor alerts optionally broadcast and added a kitchen/bar Call pickup re-ping.
- **What was done:** Tenant setting `dish_ready_alert_broadcast` (default off), targeting rules on ready/pickup WS payloads, `POST /orders/{id}/pickup-notice` with 20s cooldown, Settings checkbox, kitchen/bar Call pickup UI, docs update.
- **What was tested:** Migration, 9 unit tests, landing smoke, Settings checkbox, targeting payloads, Call pickup Notified/cooldown/429, staff_urgent unchanged, bar UI, front build clean - overall PASS.
- **Why closed:** All acceptance criteria passed; product owner feedback ready for archive.
- **Closed at (UTC):** 2026-12-05 09:18
---

# Optional ready-alert broadcast + kitchen pickup notice

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/497
- **497**

## Status
- **Implemented:** 2026-12-05T09:03:00Z (agent 010)
- Defaults: `dish_ready_alert_broadcast=false` (assigned waiter + managers; unassigned → managers only). Kitchen **Call pickup** re-ping with 20s cooldown.

## Problem / goal
Follow-up to dish-ready floor alerts (#496).

1. **Make broadcast optional** - when several waiters are signed in, default should favour **assigned-table** targeting; broadcasting to all floor roles must be a **tenant setting** (off by default or clearly optional), not forced.
2. **Kitchen pickup notice** - on `/kitchen` (and `/bar` if the same card UI), kitchen can press a **Notice / Call pickup** control on an order card to **re-alert the floor** that food is waiting (ready but not collected). Deliberate re-ping, not only the automatic ready sound.

Parent / related: #496. Coordinate with or implement immediately after the #496 alert path. Docs: `docs/0015-kitchen-display.md`.

## High-level instructions for coder
- Add a tenant setting for ready-alert routing: **assigned waiter only** when `assigned_waiter_id` is set vs optional **broadcast to floor roles** (and/or always-broadcast). Recommended default: assigned-only; no mass broadcast unless the setting is on. Document behaviour for assigned waiter, unassigned table, receptionist/helpers, owner/admin.
- Wire broadcast rules into the #496 alert routing (reuse the same sound + vibrate path).
- On kitchen (and bar) order cards, add a **Notice floor / Call pickup** button, preferably when the order has ready lines waiting for pickup.
- On press: emit WebSocket (or reuse alert channel) that triggers the same distinct ready/pickup sound (+ vibrate if enabled in #496) for the audience under the broadcast rules above.
- Optional short cooldown (e.g. 15-30s) and card feedback ("Notified") to avoid spam.
- Keep distinct from guest **call waiter** and from **Mark urgent** (`staff_urgent`): Notice = floor ping; urgent stays sort/badge unless UX deliberately combines them later.
- Permission: users who can update kitchen item status / mark urgent. Large touch target for kitchen tablets. i18n for setting + button.
- Out of scope: native push when the app is fully closed; replacing Mark urgent without a migration note.
- Docs update (`docs/0015` and/or ready-alert doc) + smoke steps.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules unless labeled urgent.

## Implementation notes
- Migration `20261205100100_tenant_dish_ready_alert_broadcast.sql`: `dish_ready_alert_broadcast` (default false).
- Payload field `broadcast` on `item_ready` / `items_ready` / `pickup_notice` (`back/app/dish_ready_alert.py`).
- Targeting: broadcast off → assigned + owner/admin; unassigned → managers only; broadcast on → all floor roles.
- `POST /orders/{id}/pickup-notice` (`order:item_status`); 20s cooldown; WS `pickup_notice` (tenant channel only).
- Settings checkbox under Kitchen stations; kitchen/bar **Call pickup** button when card has ready lines.
- Docs: `docs/0015-kitchen-display.md` updated.

## Testing instructions
1. Apply migrations: confirm `dish_ready_alert_broadcast` exists on `tenant` (migrate already applied in this env through `20261205100100`).
2. Unit: `docker compose exec back python3 -m pytest tests/test_dish_ready_alert.py -q` (expect 9 passed).
3. Landing smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LANDING_VERSION_ONLY=1 node front/scripts/test-landing-version.mjs`.
4. Manual / QA flow:
   - Owner: **Settings → Kitchen stations** → Dish-ready block shows **Broadcast to all floor roles** (off by default). Save on/off.
   - Assign waiter to a table; waiter A on Tables, waiter B on Dashboard; kitchen on `/kitchen`.
   - Mark line ready with broadcast **off**: only assigned waiter (+ owner/admin) hear dish-ready; other waiters silent.
   - Unassigned table, broadcast **off**: waiters/receptionist silent; owner/admin still hear.
   - Broadcast **on**: all floor roles hear ready alerts.
   - On kitchen card with ready lines: **Call pickup** → floor hears same sound/vibrate under the same targeting; card shows **Notified**; second press within ~20s blocked (cooldown / Wait…).
   - Confirm **Call pickup** does not toggle `staff_urgent` / Mark urgent badge.
5. Confirm front build clean: `docker logs --since 5m pos-front` shows no TS/NG errors after load.

## Test report

1. **Date/time (UTC):** start 2026-12-05T09:13:40Z; end 2026-12-05T09:18:10Z. Log window: `pos-front` / `pos-back` since ~09:13Z (also noted mid-impl TS errors 08:59-09:02Z, cleared by successful rebuilds from 09:03Z onward).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** migration column; unit tests; landing smoke; Settings Kitchen stations broadcast checkbox (default off, save on/off); pickup-notice targeting payloads (assigned / unassigned / broadcast); kitchen/bar **Call pickup** UI (Notified + cooldown); `staff_urgent` unchanged; front build clean; button contrast.
4. **Results:**
   - Migration `dish_ready_alert_broadcast` on `tenant` (boolean, default false): **PASS** - `information_schema` showed column present.
   - Unit `tests/test_dish_ready_alert.py`: **PASS** - `9 passed in 0.47s`.
   - Landing smoke: **PASS** - version `2.3.2` + demo card OK.
   - Settings broadcast checkbox default off + save on/off: **PASS** - Puppeteer on `/settings?section=kitchen-stations#kitchen-stations`; `input[name=dish_ready_alert_broadcast]` unchecked by default; save on then restore off.
   - Targeting broadcast **off** + assigned waiter: **PASS** - `POST /orders/481/pickup-notice` → `assigned_waiter_id=814`, `broadcast=false` (unit tests cover client hear rules).
   - Targeting broadcast **off** + unassigned: **PASS** - payload `assigned_waiter_id=null`, `broadcast=false` (managers-only per unit tests).
   - Targeting broadcast **on**: **PASS** - payload `broadcast=true` with assigned waiter still present.
   - Kitchen **Call pickup** → Notified + ~20s cooldown: **PASS** - UI showed Notified/disabled; API 200 then 429 (`Pickup notice cooldown …s remaining`); `cooldown_sec=20`.
   - Call pickup does not toggle `staff_urgent`: **PASS** - urgent badge stayed false; list `staff_urgent` remained `False` after multiple notices.
   - Bar page has Call pickup when ready lines: **PASS** - `/bar` showed `[data-testid=kitchen-pickup-notice]`.
   - Front build clean after load: **PASS** - no TS/NG errors in last 10m; last complete rebuilds 09:07Z.
   - Contrast (Call pickup teal on light wash): **PASS** - approx ~4.74:1 (>= AA 4.5:1).
5. **Overall:** **PASS**
6. **Product owner feedback:** Optional broadcast stays off by default and is easy to find under Kitchen stations. Call pickup is obvious on kitchen cards, gives clear Notified feedback, and the 20s cooldown stops spam without touching Mark urgent. Ready for closer archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login?tenant=1
   3. http://127.0.0.1:14202/dashboard
   4. http://127.0.0.1:14202/settings
   5. http://127.0.0.1:14202/settings?section=kitchen-stations#kitchen-stations
   6. http://127.0.0.1:14202/kitchen
   7. http://127.0.0.1:14202/bar
8. **Relevant log excerpts:**
   - `pytest tests/test_dish_ready_alert.py -q` → `9 passed in 0.47s`
   - `POST /orders/481/pickup-notice` → `200 OK` then `429 Too Many Requests` (cooldown)
   - Example success payload: `{"order_id":481,"notified":true,"cooldown_sec":20,"assigned_waiter_id":814,"broadcast":false}`
   - `pos-front`: `Application bundle generation complete` at 09:07:12Z / 09:07:17Z; no errors in last 10m
