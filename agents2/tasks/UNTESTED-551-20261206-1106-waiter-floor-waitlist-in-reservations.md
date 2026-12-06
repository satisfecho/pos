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
