# Waiter floor waitlist Seat: dialog must pick table

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/561
- **561**

## Status
- **Implemented:** 2026-12-06T13:20:00Z
- Seat on `/waiter` opens a required-table dialog; API persists `table_id` + `seated_at`.

## Problem / goal
On `/waiter`, **Seat** on a waiting-list row currently marks the entry seated without choosing a table, so the floor does not know where the party sat. Seat must open a small dialog that **requires a table**, then seat the guest and bind them to that table. Parent epic #519; related waitlist-on-floor #551 and phone/WhatsApp/Remove #558. Docs: `docs/0116-waiter-floor-design.md`, `docs/0011` (waiting list) if present.

## High-level instructions for coder
- **Seat** opens a compact dialog: guest name, party size, and a **required table select** (prefer free / suitable tables; show covers). Confirm disabled until a table is chosen; Cancel leaves waitlist unchanged.
- On confirm: mark entry seated (extend status API with required/validated `table_id` if needed), persist `table_id` (and seated time if missing) on the waitlist entry for history, and select/activate that table on the floor when the product already does so for reservation Seat.
- Soft-deleted / cancelled entries cannot be seated. Toast success; refresh waitlist + table status.
- Keep the dialog dumb-simple (one select + Confirm / Cancel). No ML table suggestion; do not invent a full reservation row unless reuse is already trivial.
- i18n; update `0116` / waiting-list docs; smoke seat-with-table path on `/waiter`.
- Work on `development`.

## What was implemented
- Migration `back/migrations/20261206140000_waiting_list_seat_table.sql`: `table_id`, `seated_at` on `waiting_list_entry`.
- `PUT /waiting-list/{id}/status` with `status=seated` **requires** validated `table_id` (tenant table, capacity >= party); rejects cancelled / non-active statuses; soft-deleted still 404.
- `/waiter` Seat opens `data-testid="waiter-floor-wl-seat-modal"` (table select + Confirm/Cancel); Confirm selects the table on the floor and refreshes waitlist + status.
- `/reservations` Mark seated uses the same table picker; Book table cancels the waitlist row after reservation create (no seat without table).
- Docs: `docs/0116-waiter-floor-design.md`, `docs/0011-table-reservation-user-guide.md`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.
- Backend tests: `back/tests/test_waiting_list_seat_table.py`.
- Puppeteer: seat dialog required-table + cancel in `front/scripts/test-waiter-floor.mjs`.

## Testing instructions
1. Migrate if needed: `docker compose exec back python -m app.migrate` (version includes `20261206140000`).
2. Backend: `docker compose exec back python3 -m pytest tests/test_waiting_list_seat_table.py tests/test_waiting_list_soft_delete.py -q` (expect pass).
3. UI: log in as demo owner → `/waiter` → Reservations rail waitlist → **Seat** on a waiting/notified row.
   - Dialog shows guest name + party size; Confirm disabled until a table is chosen.
   - Cancel closes with no status change.
   - Confirm with a free table that fits covers: toast success, row leaves active waitlist, that table is selected on the floor; entry has `table_id` / `seated_at` via API.
4. Soft-deleted / cancelled rows cannot be seated (API 404 / 400).
5. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (includes #561 dialog check).
6. Docs/handbook gate: confirm the paths above describe Seat-with-table (not seat-without-table).
