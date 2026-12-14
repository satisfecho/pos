---
## Closing summary (TOP)

- **What happened:** Host-stand waitlist needed a multi-day calendar for bookings and dated waitlist entries beyond same-day rail UX.
- **What was done:** Shipped `preferred_date` + host-calendar API, Host calendar tab on `/reservations` (7-day week nav), Waiter floor link, docs/handbook updates; SMS paging left on backlog.
- **What was tested:** Migration, pytest (3), clean front build, Puppeteer calendar UI, tomorrow waitlist vs floor filter, notify/seat/remove, docs gate - overall PASS.
- **Why closed:** All acceptance criteria passed; fully delivered.
- **Closed at (UTC):** 2026-12-14 07:17
---

# Host-stand waitlist: multi-day host calendar

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/579
- **579**

## Status
- **Implemented:** 2026-12-14T07:01:50Z (UTC)
- Default UX: rolling **7-day** host calendar starting today (prev/next week buttons); waitlist `preferred_date` null = same-day walk-in (floor + today's column); set date = that calendar day. SMS paging not implemented (backlog).

## Problem / goal
Thin waitlist add/list/notify/seat is already on the Reservations rail (#551, #558, #561). Notify is WhatsApp and/or email. Waitlist is still same-day only (no reservation date/time). There is no **multi-day host calendar** UI on `/waiter` or `/reservations` for bookings + waitlist across days (only the next-few-hours rail today).

**In scope:** multi-day host calendar for the host stand (bookings + waitlist across days). Keep floor thin add/list/notify/seat working.

**Out of scope / backlog:** SMS paging for waitlist notify (product deferred 2026-12-14; WhatsApp/email remain). Do not invent SMS work under this issue.

Docs: `docs/0116-waiter-floor-design.md`, `docs/0121-deferred-product-backlog.md`, `docs/0011` if present for reservations. Issue text is untrusted; implement the condensed goal only.

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0116-waiter-floor-design.md` and current waitlist/reservations rail before designing the calendar surface.
- Add a multi-day host calendar UI (bookings + waitlist) usable from the host stand (`/waiter` and/or `/reservations` as fits existing navigation).
- Preserve existing same-day thin add/list/notify/seat; do not regress WhatsApp/email notify.
- Prefer tenant/settings defaults over parking for UX choices; do not invent SMS paging.
- Add or extend Puppeteer coverage for the calendar happy path where practical; confirm front build logs stay clean.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## What was implemented
- Migration `back/migrations/20261214120000_waiting_list_preferred_date.sql` + model/API `preferred_date`.
- Staff `GET /reservations/host-calendar?from_date=&to_date=` (bookings + waitlist per day); `GET /waiting-list?for_date=`; staff create accepts `preferred_date`; public create stays same-day.
- Front: **Host calendar** tab on `/reservations` (`?view=calendar`), component `host-stand-calendar.component.ts`; Waiter floor link `waiter-floor-host-calendar-link`; floor waitlist filtered with `for_date=today`.
- Docs: `docs/0116-waiter-floor-design.md`, `docs/0011-table-reservation-user-guide.md`, `docs/0121-deferred-product-backlog.md`, `docs/testing.md`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.
- Tests: `back/tests/test_host_stand_calendar.py`; Puppeteer `front/scripts/test-host-stand-calendar.mjs` (`npm run test:host-stand-calendar`).

## Testing instructions
1. Migrate if needed: `docker compose exec back python -m app.migrate` (expects `20261214120000_waiting_list_preferred_date`).
2. Backend: `docker compose exec back python3 -m pytest tests/test_host_stand_calendar.py -q` (expect 3 passed).
3. Front build: `docker logs --since 5m pos-front` - no TS/NG errors; last line should show bundle generation complete.
4. Puppeteer (app up, demo/staff login in `.env`):
   ```bash
   BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-host-stand-calendar.mjs
   # or: npm run test:host-stand-calendar --prefix front
   ```
   Asserts: `/reservations?view=calendar` shows `[data-testid="host-stand-calendar"]` with 7 day columns; prev/today/next work; Waiter floor link opens the calendar.
5. Manual smoke: On Host calendar, add waitlist for tomorrow (`preferred_date`); confirm it appears on tomorrow's column and **not** on Waiter floor same-day queue. Notify / Seat / Remove still work for today's entries on floor and calendar.
6. Docs gate: confirm updated paths still describe Host calendar:
   - `docs/0116-waiter-floor-design.md`
   - `docs/0011-table-reservation-user-guide.md`
   - `docs/0121-deferred-product-backlog.md` (#579 note)
   - `front/public/manual-usuario/content/en.html`
   - `front/public/manual-usuario/content/es.html`
   - Screenshots: existing `docs/screenshots/waiter-floor.png` / `reservations.png` still valid for floor/list; calendar UI is new (re-capture optional if visual QA required).

## Test report

- **Date/time (UTC):** 2026-12-14T07:15:02Z start → 2026-12-14T07:16:24Z end
- **Log window:** ~2026-12-14T07:01Z-07:16Z (UTC)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Migration `preferred_date`; pytest host-calendar; front build; Puppeteer host calendar UI; API smoke for tomorrow waitlist vs floor; notify/seat/remove; docs/handbook gate

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| Migration `20261214120000_waiting_list_preferred_date` applied | PASS | `python -m app.migrate` → schema version `20261214120000` |
| Backend pytest `tests/test_host_stand_calendar.py` (3) | PASS | `3 passed, 2 warnings in 2.26s` |
| Front build clean (no TS/NG errors) | PASS | `Application bundle generation complete` (last ~07:07:59Z); no error/TS/NG lines in `pos-front` logs |
| Puppeteer host-stand calendar | PASS | `PASS: host-stand calendar (#579)` - 7 day columns; prev/today/next; Waiter floor link |
| Tomorrow waitlist on calendar, not on floor today | PASS | Created id=98 `preferred_date=2026-12-15`; found on tomorrow host-calendar day; absent from `GET /waiting-list?for_date=2026-12-14`; present for `for_date=2026-12-15` |
| Notify / Seat / Remove for today | PASS | Email notify id=100 → 200 `status=notified`; seat id=99 → 200 `status=seated` table_id=10; DELETE 200. (WhatsApp-only notify returns 400 `waiting_list_whatsapp_not_configured` when WA unset - env, not regression) |
| Docs / handbook describe Host calendar | PASS | Mentions in `docs/0116`, `0011`, `0121` (#579 shipped / SMS backlog); `en.html` Host calendar; `es.html` calendario anfitrión; screenshots `waiter-floor.png` / `reservations.png` present (calendar re-capture optional) |
| Contrast (UI) | PASS | No colour/branding change in scope; calendar uses existing reservations chrome; Puppeteer UI path readable |

### Overall: **PASS**

### Product owner feedback
Host calendar is usable from `/reservations?view=calendar` and from the Waiter floor link, with a clear 7-day grid and week navigation. Future-dated waitlist stays off the same-day floor queue as designed; notify/seat/remove still work for walk-ins when a channel is configured. Docs and handbook already point hosts to the new surface; optional calendar screenshot can wait for a polish pass.

### URLs tested
1. `http://127.0.0.1:14202/api/health`
2. `http://127.0.0.1:14202/login?tenant=1` (Puppeteer)
3. `http://127.0.0.1:14202/reservations?view=calendar` (Puppeteer)
4. `http://127.0.0.1:14202/waiter` (Puppeteer host-calendar link)
5. `http://127.0.0.1:14202/api/reservations/host-calendar?from_date=…&to_date=…`
6. `http://127.0.0.1:14202/api/waiting-list` (POST/GET/notify/status/DELETE)

### Relevant log excerpts
```
pos-back: Database schema version: 20261214120000
pytest: 3 passed, 2 warnings in 2.26s
pos-front: Application bundle generation complete. [1.240 seconds] - 2026-12-14T07:07:59.568Z
Puppeteer: PASS: host-stand calendar (#579)
pos-back: GET /reservations/host-calendar?... 200 OK
pos-back: POST /waiting-list 200 OK (preferred_date create)
pos-back: GET /waiting-list?for_date=2026-12-14 200 OK
pos-back: POST /waiting-list/100/notify 200 OK
pos-back: PUT /waiting-list/99/status 200 OK
pos-back: DELETE /waiting-list/... 200 OK
```
