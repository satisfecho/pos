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
