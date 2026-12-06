---
## Closing summary (TOP)

- **What happened:** Waiters needed one-tap waitlist add and an active queue inside the `/waiter` Reservations rail, with phone-or-email plus simple notify prefs.
- **What was done:** Waiting-list schema/API gained email and notify prefs; Notify sends opted-in channels or marks notified; floor rail, public `/waitlist`, and staff Waitlist UI were wired with docs/i18n.
- **What was tested:** Migration, waiter-floor smoke, staff create/notify/seat, public waitlist, and docs gate all **PASS** on amvara3 (`127.0.0.1:14202`).
- **Why closed:** All acceptance criteria passed; tester overall **PASS**.
- **Closed at (UTC):** 2026-12-06 16:31
---

# Waiter floor: add to waitlist + show queue inside Reservations (simple notify prefs)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/551
- **551**

## Status
- **Implemented** on `development` (010 feature coder). Ready for tester.

## Problem / goal
On `/waiter`, when the floor is crowded, waiters need **one-tap Add to waitlist**, a short guest form (name, party, phone and/or email, WhatsApp/email notify prefs), and the **active waitlist shown inside the Reservations rail** next to upcoming bookings - without leaving for `/reservations` unless they want the full tab.

Reuse existing waitlist APIs and product in `docs/0011-table-reservation-user-guide.md`. Floor design: `docs/0116-waiter-floor-design.md`. Related: reservations panel #521 / #550; epic #519.

## What was done
- Migration `back/migrations/20261206120000_waiting_list_email_notify_prefs.sql`: nullable phone, `customer_email`, `notify_whatsapp`, `notify_email`.
- Create DTO/API: name + party + phone and/or email; notify prefs; public + staff create share validation.
- `POST /waiting-list/{id}/notify`: send opted-in WhatsApp/email when configured (clear 400 if not), then mark `notified`; no prefs = mark only.
- `/waiter` Reservations rail: Add to waitlist form, compact queue, Notify/Seat; public `/waitlist` form parity; staff `/reservations` Waitlist shows email/channels + Notify.
- Docs: `docs/0116-waiter-floor-design.md`, `docs/0011-table-reservation-user-guide.md`; i18n keys under `WAITER_FLOOR.*` / `WAITLIST.*`.

## Testing instructions
1. Migrate if needed: `docker compose exec back python -m app.migrate` (version includes `20261206120000`).
2. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (expects waitlist section + add form when `reservation:write`).
3. Manual `/waiter`: expand Reservations → **Add to waitlist** → name, party, phone and/or email, optional WhatsApp/Email prefs → submit → toast + row in waitlist section.
4. **Notify** on a waiting row: if prefs need a channel that is not configured, expect a clear error (no silent success). Without prefs, mark-notified path still works. **Seat** marks seated and removes from active list.
5. Public `/waitlist/1`: phone-or-email + prefs; success screen.
6. Docs gate: skim updated `docs/0116-waiter-floor-design.md` and `docs/0011-table-reservation-user-guide.md` for #551 wording.

### Docs / handbook paths touched
- `docs/0116-waiter-floor-design.md`
- `docs/0011-table-reservation-user-guide.md`
- No new handbook screenshots this pass (compact rail section; existing waiter-floor captures still apply).

## Test report

1. **Date/time (UTC):** 2026-12-06T16:30:07Z start - 2026-12-06T16:32:00Z end. Log window: `docker logs --since 10m` around that interval.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay; HAProxy `127.0.0.1:14202`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` @ `aaa99562f`.
3. **What was tested:** Migration includes waitlist email/notify prefs; waiter-floor smoke for Add to waitlist UI; staff create/notify/seat API paths; public `/waitlist/1` phone-or-email + prefs + success; docs #551 wording.
4. **Results:**
   - Migration includes `20261206120000`: **PASS** - `Database is up to date (version 20261206140000)`; applied list includes `20261206120000_waiting_list_email_notify_prefs.sql`.
   - Waiter floor smoke (waitlist section + add form): **PASS** - `test-waiter-floor.mjs` logged `Waitlist add form OK (#551)` and overall PASS.
   - Staff add (name/party/phone and/or email + prefs): **PASS** - `POST /api/waiting-list` created id 53 (phone+email+prefs) and id 55 (email-only); Puppeteer exercised floor add form.
   - Notify clear error when channel not configured: **PASS** - `POST /waiting-list/53/notify` → HTTP 400 `waiting_list_whatsapp_not_configured` ("WhatsApp is not configured for this restaurant").
   - Notify without prefs (mark-only): **PASS** - id 54 → HTTP 200, `status=notified`, `marked_only=true`.
   - Seat removes from active list: **PASS** - `PUT /waiting-list/54/status` with `table_id=5` → `status=seated`, `seated_at` set; subsequent `GET /waiting-list` no longer lists id 54 among active rows.
   - Public `/waitlist/1` phone-or-email + prefs + success: **PASS** - fields `#wl-name/#wl-party/#wl-phone/#wl-email` + WhatsApp/email prefs; email-only submit → success title "You are on the waiting list". Public `POST /api/public/tenants/1/waiting-list` also 200 (id 52).
   - Docs gate (#551 wording): **PASS** - `docs/0116-waiter-floor-design.md` Waiting list section + shipped row for #551; `docs/0011-table-reservation-user-guide.md` documents phone/email, notify prefs, floor rail, notify/seat APIs. No new handbook screenshots required this pass.
5. **Overall:** **PASS**
6. **Product owner feedback:** Floor waitlist is usable without leaving `/waiter`: add form, clear notify failures when WhatsApp is missing, and mark-only notify when guests skip prefs. Public waitlist parity (email-only + notify checkboxes + success screen) matches the staff contract.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1 (via `test-waiter-floor.mjs`)
   2. http://127.0.0.1:14202/waiter
   3. http://127.0.0.1:14202/waitlist/1
8. **Relevant log excerpts:**
   - `POST /waiting-list/53/notify` → 400 (`waiting_list_whatsapp_not_configured`)
   - `POST /waiting-list/54/notify` → 200 (mark-only)
   - `PUT /waiting-list/54/status` → 200 (seated, table_id=5)
   - `POST /public/tenants/1/waiting-list` → 200
   - `pos-front`: no TS/NG errors in the test window
