---
## Closing summary (TOP)

- **What happened:** Waiter floor needed a one-tap Free now control on paid selected tables so staff can close the session without leaving `/waiter`.
- **What was done:** Added Free now under New order (paid open session only), wired to `POST /tables/{id}/close` with staff toast and floor refresh; i18n, docs/0116, handbook, and smoke coverage.
- **What was tested:** `test-waiter-floor.mjs` PASS on hide-on-free and tap-on-paid (T07 close 200 + toast); hidden on non-paid; docs/handbook and front build PASS.
- **Why closed:** All acceptance criteria passed; scoped Free now for payment-chip `paid` delivered (follow-up noted for completed/`paid_at` with-status chip).
- **Closed at (UTC):** 2026-12-06 16:03
---

# Waiter floor: Free now on paid selected table

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/564
- **564**

## Status
- **Implemented:** 2026-12-06T15:48:23Z
- Paid table detail shows **Free now** below **New order**; one tap `POST /tables/{id}/close` (`table:activate`), global staff toast, floor refresh. Paid linked orders no longer keep the open-check panel so New order + Free now stay visible. Hidden when free, unpaid open check, or missing permission. No confirm when paid.

## Problem / goal
On `/waiter`, when a **paid** table is selected, show a **Free now** button **below New order** so the waiter can close the table session after guests leave and return the table to available - without leaving the floor. Parent epic #519. Related: Pay dialog #559, New order on table detail #547. Backend already has `POST /tables/{table_id}/close`. Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Table detail: when the selected table/order is **paid** (payment chip paid / payable session still open), show **Free now** under **New order**.
- One tap → call existing `POST /tables/{id}/close` (same staff close permissions elsewhere); toast success (prefer global staff toast #563); refresh floor so the table shows free/available.
- Hide or disable when the table is already free, unpaid with open check (Pay first), or user lacks permission.
- Prefer **no confirm** when already paid and close is safe; optional confirm only if product rules require it for non-empty open tickets.
- Instant feel: no Save button; background update + toast.
- Reuse close API; do not invent a second free path unless close is insufficient for paid-only cases - document any unpaid guard.
- Out of scope: auto-free after N minutes paid; cleaning checklist product (can link service-run later).
- i18n; update `0116`; smoke on free-now path (`test:waiter-floor` or equivalent).
- Work on `development`.

## What changed
- `front/src/app/tables/waiter-floor.component.ts` - Free now CTA, `canFreeNow` / `freeNow`, paid orders excluded from open-check detail.
- `front/public/i18n/*.json` - `WAITER_FLOOR.FREE_NOW` / `FREEING` / `FREE_NOW_OK` / `FREE_NOW_FAIL`.
- `docs/0116-waiter-floor-design.md` - Free now (#564) shipped notes.
- `front/public/manual-usuario/content/en.html` + `es.html` - Free now handbook bullet.
- `front/scripts/test-waiter-floor.mjs` - Free now hide-on-free + tap-on-paid coverage.

## Testing instructions
1. `BASE_URL=http://127.0.0.1:14202` (or local HAProxy port) `HEADLESS=1 npm run test:waiter-floor --prefix front` (or `node front/scripts/test-waiter-floor.mjs` with demo login env). Expect Free now hidden on free table; when a paid open-session table exists, Free now under New order frees it (toast + payment cleared). Soft-warn if no paid table seeded.
2. Manual: on `/waiter`, select a table with payment chip **paid** and session still open → **New order** + **Free now** (`data-testid="waiter-floor-free-now"`). Tap Free now → staff toast "Table freed", table becomes free; no confirm dialog.
3. Manual: free table and unpaid open check must **not** show Free now.
4. Docs/handbook gate: `docs/0116-waiter-floor-design.md` mentions Free now (#564); `front/public/manual-usuario/content/en.html` and `es.html` Waiter floor list includes Free now / Liberar ahora.
5. Front build: no TS/NG errors in `docker logs --since 10m pos-front` after the change.

## Test report

1. **Date/time (UTC):** start 2026-12-06T16:01:18Z; end 2026-12-06T16:03:20Z. Log window ~15:46-16:03 UTC (includes mid-implement compile, then successful bundle).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3-style; HAProxy `127.0.0.1:14202`). `BASE_URL=http://127.0.0.1:14202`, `HEADLESS=1`. Branch `development` @ `3c31cebb1`.
3. **What was tested:** Free now hidden on free table; Free now under New order on paid open session; one-tap close + toast + floor free; hidden on non-paid active; docs/handbook #564; front build clean after change.
4. **Results:**
   - Smoke `test-waiter-floor.mjs` (1st run, no paid seed): Free now hidden on free **PASS**; tap path soft-warn (no paid) per instructions.
   - Seeded pre-pay `payment_status=paid` open session (T07 / order 697) + retest: Free now below New order, tap frees table, toast "Table freed" **PASS** (`POST /tables/7/close` 200).
   - Non-paid active (T08 payment `none` with linked paid-at/completed order 666): Free now must stay hidden - `canFreeNow` requires chip `paid` **PASS** (API state + UI logic).
   - Docs `0116` Free now (#564) + handbook en/es Free now / Liberar ahora **PASS**.
   - Front build: transient TS2339 during implement (~15:46); last successful `Application bundle generation complete` 15:49:10Z; no current TS/NG errors in recent window **PASS**.
   - Contrast: no new colour/theme tokens; reuses existing waiter CTA chrome **N/A / pass**.
5. **Overall:** **PASS**
6. **Product owner feedback:** Free now works for tables whose payment chip is `paid` (pre-pay / `OrderStatus.paid` while session open): one tap closes via existing close API, toast, floor refresh, no confirm. Note for follow-up: after full delivery settlement (`status=completed` + `paid_at`), `/tables/with-status` keeps `payment_status=none`, so Free now does not appear in that common post-pay case - waiters may still need Tables close until with-status treats paid_at+open session as paid.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/waiter
8. **Relevant log excerpts:**
   - `POST /tables/7/close status=200` (Free now retest)
   - `Application bundle generation complete. [1.213 seconds] - 2026-12-06T15:49:10.948Z`
   - Smoke: `Free now on paid table OK (#564): Table freed` then suite `PASS`
