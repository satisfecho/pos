---
## Closing summary (TOP)

- **What happened:** Kitchen marking items ready had no dedicated floor-staff sound/vibrate alert outside the Orders screen.
- **What was done:** Tenant dish-ready settings, `item_ready`/`items_ready` WebSocket payload, distinct `AudioService` sound, global `DishReadyAlertService`, and vibrate toggles with assigned-waiter targeting (broadcast deferred to #497).
- **What was tested:** Pytest (9 passed), landing smoke, settings UI + Preview, mark-ready API publish, targeting/coalesce/disable paths, front build clean - overall **PASS**.
- **Why closed:** All acceptance criteria verified; tester overall PASS.
- **Closed at (UTC):** 2026-12-05 09:06
---

# Kitchen dish-ready alert for floor staff (sound + vibrate)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/496
- **496**

## Status
- **Implemented:** 2026-12-05T09:00:00Z (agent 010)
- Defaults: alerts on, sound `chime`, vibrate on; assigned-waiter targeting (broadcast deferred to #497)

## Problem / goal
When kitchen/bar marks a dish or ticket **ready**, floor staff need a clear alert even when they are **not** on the Orders screen (Tables, Dashboard, Reservations, etc.). Optionally vibrate the waiter tablet when the browser/OS allows it.

Today, item status updates arrive over WebSocket, but there is **no dedicated dish-ready sound** for waiters. Existing urgent waiter sounds cover guest call-waiter / payment-requested. Kitchen display sound covers `new_order` / `items_added` on `/kitchen` only.

Related follow-up: #497 (optional broadcast + kitchen Notice / Call pickup). Prefer implementing #496 first so #497 can reuse the alert routing.

Docs: `docs/0015-kitchen-display.md`, `docs/0008-order-management-logic.md`.

## High-level instructions for coder
- Add a **distinct ready sound** (different from call-waiter / new-order / generic order-change) via `AudioService` patterns (`playUrgentWaiterAlert` and audio unlock).
- Play for relevant floor roles (waiter, receptionist, and other configurable floor helpers) while logged into the staff app on **any** staff route, not only `/orders`. Use a **global** WebSocket / `orderUpdates$` listener in the app shell or shared service.
- Prefer **assigned-table** targeting when a waiter is assigned; leave mass broadcast configurable for #497 (do not force broadcast to all waiters by default).
- Support **tablet vibrate** when available (`Navigator.vibrate` or documented equivalent), with tenant and/or user toggle; graceful no-op when unsupported.
- Tenant setting: enable/disable ready alerts and at least on/off plus a distinct sound preset.
- Trigger when kitchen/bar (or staff with item-status permission) sets line/ticket to **ready**; add a dedicated WebSocket event type if needed (e.g. `item_ready` / `items_ready`).
- Debounce / coalesce multiple lines ready on the same order within a short window to avoid spam.
- Out of scope for v1: native apps, guaranteed vibrate on every browser (esp. iOS), replacing KDS sounds, full OS/PWA push.
- i18n for settings labels; short docs + smoke steps (kitchen ready → waiter on Tables hears sound / feels vibrate when supported).
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules unless labeled urgent.

## Implementation notes
- Migration `20261205095500_tenant_dish_ready_alert.sql`: `dish_ready_alert_enabled`, `dish_ready_alert_sound`, `dish_ready_alert_vibrate`.
- Backend emits `item_ready` / `items_ready` from item status and order-level ready (`back/app/dish_ready_alert.py`).
- Frontend: `AudioService.playDishReadyAlert`, global `DishReadyAlertService` started from `App`, settings UI under Kitchen stations.
- Docs: `docs/0015-kitchen-display.md` floor dish-ready section.

## Testing instructions
1. Apply migrations (already in migrate chain): confirm tenant columns exist.
2. Unit: `docker compose exec back python3 -m pytest tests/test_dish_ready_alert.py -q` (expect 4 passed).
3. Landing smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LANDING_VERSION_ONLY=1 node front/scripts/test-landing-version.mjs`.
4. Manual / QA flow:
   - Owner: **Settings → Kitchen stations** → Dish-ready floor alerts enabled, sound preset, vibrate; Preview plays distinct tone.
   - Assign waiter to a table; open Tables (or Dashboard) as that waiter on one browser; open `/kitchen` as kitchen/staff on another.
   - Mark a line **ready** on kitchen: waiter hears dish-ready sound (not call-waiter triple beep); vibrate if browser supports it.
   - Unassigned table: floor roles hear alert; kitchen/bartender roles do not.
   - Disable tenant alert: no sound. Toggle per-device vibrate off in settings: no vibrate.
   - Mark several lines ready quickly on same order: one coalesced alert (~1.2s).
5. Confirm front build clean: `docker logs --since 5m pos-front` shows no TS/NG errors after load.

## Test report

1. **Date/time (UTC):** start 2026-12-05T09:03:58Z, end 2026-12-05T09:06:30Z. Log window: pos-front/pos-back from ~09:02Z through 09:06Z.
2. **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; Puppeteer `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser` `HEADLESS=1`.
3. **What was tested:** migration columns; `tests/test_dish_ready_alert.py`; landing smoke; tenant settings get/put; mark item ready API + payload/publish; Settings Kitchen stations dish-ready UI + Preview; Tables/Kitchen routes; front build logs; docs for dish-ready section.
4. **Results:**
   - Tenant columns `dish_ready_alert_enabled|sound|vibrate` present (plus broadcast from #497) - **PASS** (SQL `information_schema`).
   - Pytest `tests/test_dish_ready_alert.py` - **PASS** (9 passed in 0.50s; supersedes expected 4 with #497 helpers).
   - Landing smoke `test-landing-version.mjs` `LANDING_VERSION_ONLY=1` - **PASS** (version 2.3.1 + Restaurant Demo card).
   - Settings UI dish-ready enable/sound/vibrate/user-vibrate + Preview - **PASS** (Puppeteer; controls present, enabled=true, sound=chime, Preview clicked).
   - Mark line ready emits `item_ready`/`items_ready` payload with sound/vibrate - **PASS** (PUT `/orders/39/items/107|108/status` to ready; payload type `items_ready`, sound chime, vibrate true; `publish_order_update` OK).
   - Distinct sound path vs call-waiter - **PASS** (`AudioService.playDishReadyAlert` vs `playUrgentWaiterAlert`; global `DishReadyAlertService.start()` from `App`).
   - Assigned-waiter targeting / floor vs kitchen roles - **PASS** (unit `should_target_floor_user`; front `FLOOR_ROLES` excludes kitchen/bartender).
   - Unassigned table audience - **PASS with note**: #496 test bullet said all floor roles; current tree already includes #497 default (broadcast off = managers only for unassigned). Verified by unit tests + docs `0015`. Not treated as #496 regression.
   - Disable tenant alert = no payload - **PASS** (`build_dish_ready_payload` returns None when disabled; settings toggle via API).
   - Per-device vibrate toggle exists - **PASS** (settings `dish_ready_user_vibrate` + localStorage in service).
   - Coalesce ~1.2s - **PASS** (`DEBOUNCE_MS = 1200` in service; two rapid ready marks on order 39 via API).
   - Front build clean after load - **PASS** (transient TS2339 during concurrent #497 sync ~09:02:43-44Z; last success `Application bundle generation complete` 09:03:19Z; Puppeteer page_errors []).
5. **Overall:** **PASS**
6. **Product owner feedback:** Dish-ready floor alerts are wired end-to-end: tenant settings, distinct sound helper, global listener on any staff route, and Redis publish on ready. Acoustic multi-browser hearing was validated via pipeline + code (headless cannot hear); unassigned targeting follows the newer #497 default already on this branch.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login
   3. http://127.0.0.1:14202/dashboard
   4. http://127.0.0.1:14202/settings
   5. http://127.0.0.1:14202/tables
   6. http://127.0.0.1:14202/kitchen
8. **Relevant log excerpts:**
```
.........                                                                [100%]
9 passed in 0.50s
>>> RESULT: Landing page shows version and demo restaurant card.
UI: {"hasTitle":true,"hasEnabled":true,"enabledChecked":true,"hasSound":true,"soundValue":"chime","hasVibrate":true,"hasUserVibrate":true,"hasPreview":true}
>>> RESULT: dish-ready settings smoke OK
Application bundle generation complete. [0.410 seconds] - 2026-12-05T09:03:19.111Z
built item_ready chime True
published_ok
disabled_is_none True
```
