---
## Closing summary (TOP)

- **What happened:** Waiter floor **Seat** on a waitlist row seated guests without choosing a table, so the floor had no table binding.
- **What was done:** Required-table Seat dialog on `/waiter` (and reservations Mark seated); API `PUT /waiting-list/{id}/status` with `status=seated` requires validated `table_id`; migration adds `table_id` / `seated_at`; docs and handbook updated.
- **What was tested:** Migrate, pytest (5 passed), Puppeteer seat dialog + cancel, live API seat/guards, docs/handbook gate - overall **PASS**.
- **Why closed:** All acceptance criteria passed; tester handed off as CLOSED.
- **Closed at (UTC):** 2026-12-06 17:53
---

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

## Test report

1. **Date/time (UTC):** 2026-12-06T17:52:06Z start; finished ~2026-12-06T17:53:30Z. Log window: `docker logs --since 30m` (front/back).
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced via `./scripts/git-sync-development.sh`).
3. **What was tested:** Migrate `20261206140000`; pytest seat-table + soft-delete; `/waiter` Seat dialog (required table + cancel) via Puppeteer; live API seat confirm (`table_id`/`seated_at`) + cancelled 400 / soft-delete 404 / missing table 400; docs `0116` + `0011` + handbook EN/ES Seat-with-table copy.
4. **Results:**
   - Migrate includes `20261206140000_waiting_list_seat_table.sql` - **PASS** (schema version `20261206140000`).
   - `pytest tests/test_waiting_list_seat_table.py tests/test_waiting_list_soft_delete.py -q` - **PASS** (5 passed).
   - UI Seat dialog: opens `waiter-floor-wl-seat-modal`, Confirm disabled until table, Cancel closes unchanged - **PASS** (Puppeteer: `Waitlist Seat dialog (required table + cancel) OK (#561)`).
   - Confirm seats with `table_id` + `seated_at` - **PASS** (API PUT entry 66 → `status=seated`, `table_id=7`, `seated_at` set, HTTP 200).
   - Soft-deleted / cancelled cannot seat - **PASS** (cancelled → HTTP 400 `waiting_list_cannot_seat`; soft-deleted → HTTP 404 `waiting_list_entry_not_found`; pytest same).
   - Smoke `test-waiter-floor.mjs` overall PASS including #561 line - **PASS**.
   - Docs/handbook gate (Seat requires table, not seat-without-table) - **PASS** (`docs/0116` waitlist Seat dialog; `docs/0011` Mark seated / Seat; handbook EN/ES Waiting list / Lista de espera bullets).
   - Front build window - **PASS** (no TS/NG errors in `pos-front` logs for the test window).
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiters can no longer seat a walk-in without choosing a table; the floor dialog and API both enforce it, and history keeps `table_id` / `seated_at`. Soft-delete and cancelled guards behave as expected. Docs and the user handbook already describe the Seat-with-table flow.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/waiter
   3. http://127.0.0.1:14202/ (health 200)
8. **Relevant log excerpts:**
   - Migrate: `Database is up to date (version 20261206140000)`
   - Pytest: `5 passed, 2 warnings in 2.58s`
   - Puppeteer: `Waitlist Seat dialog (required table + cancel) OK (#561)` then overall `PASS: Waiter floor hub...`
   - API seat: `PUT ... status=seated table_id=7` → 200 with `seated_at=2026-12-06T17:53:07.454990+00:00`
   - API guards: cancelled seat 400; soft-deleted seat 404; missing `table_id` 400 `waiting_list_table_required`
