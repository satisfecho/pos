# Waiter floor waitlist: phone, WhatsApp link, soft-delete Remove

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/558
- **558**

## Status
- **In progress → implemented** on `development` (agent 010). Soft-delete migration applied; waiter rail shows phone / WhatsApp / Remove.

## Problem / goal
On `/waiter` Reservations waitlist (builds on #551), show each guest phone, offer a one-tap WhatsApp deep link, and add Remove that soft-deletes the row (hidden from active queue, kept for audit). Docs: `docs/0116-waiter-floor-design.md`, `docs/0011` waitlist as linked from the issue.

## High-level instructions for coder
- Waitlist rows: show phone when present (compact; optional `tel:`). WhatsApp when phone present: prefer `https://wa.me/<digits>` after normalizing to digits/country; soft-fail toast if invalid.
- Remove: staff-only soft-delete (`deleted_at` + `deleted_by_user_id`, or a distinct terminal status if product language already fits; prefer real soft-delete timestamps when cancel is also used for no-show). Row leaves active view immediately; toast.
- Active `GET` waitlist must omit soft-deleted rows; do not expose them on public waitlist. Tenant scope + existing waitlist / `reservation:write` permission.
- Keep Notify / Seat; avoid clutter (icons or short labels).
- Out of scope: Twilio auto-send from this button; hard delete / GDPR purge UI; SMS deep links.
- i18n; update `0116` / waitlist docs briefly; smoke waiter waitlist phone + remove.
- Work on `development`.

## What was implemented
- Migration `back/migrations/20261206130000_waiting_list_soft_delete.sql`: `deleted_at`, `deleted_by_user_id` on `waiting_list_entry`.
- Model + `DELETE /waiting-list/{id}` soft-delete (`reservation:write`); `GET /waiting-list` always omits soft-deleted; status/notify ignore deleted rows.
- Waiter floor (`/waiter`): phone + `tel:`, WhatsApp `wa.me` link (toast if invalid digits), **Remove** with optimistic hide + toast.
- i18n keys under `WAITER_FLOOR.WAITLIST_*` in all locales; docs `0116` + `0011`.
- Pytest `back/tests/test_waiting_list_soft_delete.py`; Puppeteer asserts in `front/scripts/test-waiter-floor.mjs`.

## Testing instructions
1. Migrate: `docker compose exec back python -m app.migrate` (version includes `20261206130000`).
2. Backend: `docker compose exec back python3 -m pytest tests/test_waiting_list_soft_delete.py -q` (expect pass).
3. UI: log in as staff with `reservation:write` → `/waiter` → open Reservations rail.
4. Ensure a waitlist row with phone (add via form or API). Confirm phone/`tel:` and WhatsApp link (`https://wa.me/<digits>`).
5. Click **Remove** → row disappears; toast success; `GET /api/waiting-list` no longer returns that id; DB row still has `deleted_at` set.
6. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` - expect log line `Waitlist phone + WhatsApp + Remove OK (#558)`. (Note: later #555 service-run assert may fail independently of this feature on some demos.)
7. Docs gate: `docs/0116-waiter-floor-design.md`, `docs/0011-table-reservation-user-guide.md` describe phone / WhatsApp / soft-delete Remove.
8. Front build: `docker logs --since 10m pos-front` shows no TS/NG errors after pull.
