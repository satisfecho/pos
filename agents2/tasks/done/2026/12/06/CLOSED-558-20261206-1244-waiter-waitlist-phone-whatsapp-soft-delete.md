---
## Closing summary (TOP)

- **What happened:** Waiter floor waitlist needed guest phone display, a WhatsApp deep link, and soft-delete Remove for audit-safe queue cleanup.
- **What was done:** Soft-delete columns and `DELETE /waiting-list/{id}` omit deleted rows from active GET; waiter rail shows phone/`tel:`, `wa.me` WhatsApp, and Remove with optimistic hide; i18n and docs 0116/0011 updated.
- **What was tested:** Pytest soft-delete, API create/DELETE/GET omit + DB audit fields, Puppeteer phone/WhatsApp/Remove smoke, docs gate, and front build logs - all PASS.
- **Why closed:** All acceptance criteria passed; product owner feedback ready to close.
- **Closed at (UTC):** 2026-12-06 18:03
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-06T18:01:20Z, end 2026-12-06T18:02:23Z. Log window: ~18:01-18:03Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced via `./scripts/git-sync-development.sh`).
3. **What was tested:** Migration soft-delete columns; pytest soft-delete; staff API create/list/DELETE omit + DB `deleted_at`/`deleted_by_user_id`; Puppeteer waiter waitlist phone/`tel:`/WhatsApp/`Remove`; docs 0116 + 0011; front compile logs.
4. **Results:**
   - Migration includes `20261206130000_waiting_list_soft_delete.sql`: **PASS** - schema at `20261206140000` (includes 20261206130000).
   - `pytest tests/test_waiting_list_soft_delete.py -q`: **PASS** - 1 passed in 1.64s.
   - API soft-delete (cookie auth): **PASS** - created id=71 phone=+34600111222; DELETE 200; GET omit; DB `has_deleted_at=t`, `has_deleted_by=t`.
   - UI phone + WhatsApp + Remove: **PASS** - smoke log `Waitlist phone + WhatsApp + Remove OK (#558)`; smoke also DELETE `/waiting-list/72` 200.
   - Docs gate (0116 + 0011 phone/WhatsApp/soft-delete Remove): **PASS** - both docs describe #558 behaviour.
   - Front build logs (10m): **PASS** - no TS/NG/error lines in `pos-front`.
5. **Overall:** **PASS**
6. **Product owner feedback:** Waitlist Remove soft-deletes correctly and stays off the active staff list while the row remains auditable in the DB. Floor UI shows phone and a valid `wa.me` link without needing the full Reservations tab. Ready to close #558 from a verification standpoint.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/login?tenant=1`
   2. `http://127.0.0.1:14202/waiter`
   3. `http://127.0.0.1:14202/api/token` (login)
   4. `http://127.0.0.1:14202/api/waiting-list` (GET/POST)
   5. `http://127.0.0.1:14202/api/waiting-list/71` (DELETE)
8. **Relevant log excerpts:**
   - Smoke: `Waitlist phone + WhatsApp + Remove OK (#558)` then overall `PASS: Waiter floor hub...`
   - `pos-back`: `POST /waiting-list` 200 (id path for 71/72); `DELETE /waiting-list/71` 200; `DELETE /waiting-list/72` 200; subsequent `GET /waiting-list` 200.
   - DB: `id=71 ... has_deleted_at | t | has_deleted_by | t`
   - `pos-front` 10m: zero matches for error/TS/NG failed.
