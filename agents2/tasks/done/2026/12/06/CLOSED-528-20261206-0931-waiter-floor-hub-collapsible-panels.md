---
## Closing summary (TOP)

- **What happened:** Waiter floor hub gained collapsible reservations and kitchen/bar/orders panels plus in-route table selection so waiters stay on `/waiter`.
- **What was done:** Implemented collapse prefs, strip cues from orders APIs, table detail panel with secondary full-orders escape, docs update, and extended `test:waiter-floor` smoke coverage.
- **What was tested:** Puppeteer `test-waiter-floor.mjs` PASS on BASE_URL 14202 (collapse persist, table select stays on `/waiter`, deselect restores panels); front compile clean; health/API 200.
- **Why closed:** All testing criteria passed; overall PASS.
- **Closed at (UTC):** 2026-12-06 10:16
---

# Waiter floor hub: collapsible reservations + kitchen/bar/orders strip; table tap stays on /waiter

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/528
- **528**

## Status
- **Implemented** on `development` (2026-12-06T09:36:31Z).
- Collapsible reservations + kitchen/bar/orders strip; table tap stays on `/waiter` with detail panel; Seat selects table instead of navigating away.
- Collapse prefs: `localStorage` keys `waiter-floor.reservationsCollapsed`, `waiter-floor.stripCollapsed`.
- Strip v1 cues: ready items, held courses, open checks, payment-pending tables (`GET /orders` + with-status).
- Docs: `docs/0116-waiter-floor-design.md`. Smoke: `test:waiter-floor` extended.

## Problem / goal
Waiters should stay on `/waiter` as the service hub. Today the aside shows upcoming reservations and tapping a table navigates to `/staff/orders`. Extend Waiter floor with a collapsible kitchen/bar/orders strip, collapsible reservations, and table selection that shows table/check context on the same route instead of leaving.

Parent epic: #519. Related: #520, #521, #522, #523, #526 (shared staff header), #530 (pan/zoom persistence). Design: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Work on **`development`**. Reuse existing APIs (tables with-status, reservations, kitchen/order endpoints) before inventing new ones.
- Add collapsible **reservations** panel and collapsible **kitchen / bar / orders** strip (compact waiting/next cues - minimal v1, not a full KDS). Remember collapse prefs locally or via tenant UI pref. Layout reflows so open panels / floor gain space; both collapsed → max floor.
- **Table tap:** selection mode on `/waiter` - highlight table; replace reservations + strip with **table detail** (name, covers, open duration, line/status summary, primary actions). Deselect restores reservations + strip. Prefer no navigation to `/staff/orders` for the common path; keep a secondary “open full orders” escape if needed.
- Permissions: waiters without `table:write` stay read-only on layout; order actions follow existing order permissions.
- Out of scope v1: full Kitchen/Bar KDS replacement; host-stand waitlist; layout edit on Waiter floor.
- i18n for new chrome; update `docs/0116-waiter-floor-design.md`; extend `test:waiter-floor` (collapse + table select stays on `/waiter`).
- Keep shared staff POS header (`app-staff-pos-page-header` / toolbar) stable while adding hub chrome.

## Testing instructions
1. Ensure stack is up (e.g. HAProxy on `http://127.0.0.1:14202` or `4202`).
2. Log in as demo/admin for tenant 1; open `/waiter`.
3. Confirm reservations panel and kitchen/bar/orders strip are visible; use collapse toggles (`waiter-floor-reservations-toggle`, `waiter-floor-orders-strip-toggle`) and reload - prefs persist.
4. Tap a table: URL stays on `/waiter`; table detail panel appears; reservations + strip hide; secondary **Open full orders** link present.
5. Deselect (close control or background click without drag): hub panels restore; still on `/waiter`.
6. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (or `npm run test:waiter-floor --prefix front` with credentials from `.env`).
7. Check `docker logs --since 10m pos-front` for Angular compile errors after code pull.

## Test report

1. **Date/time (UTC):** 2026-12-06T10:15:20Z start - 2026-12-06T10:15:52Z end. Log window: `docker logs --since 15m` (pos-front, pos-back).
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style stack). `BASE_URL=http://127.0.0.1:14202`. Branch: `development`. HEADLESS=1 Puppeteer (`front/scripts/test-waiter-floor.mjs`). Demo admin login (tenant 1).
3. **What was tested:** Collapsible reservations + kitchen/bar/orders strip with persistence; table tap stays on `/waiter` with detail panel and Open full orders escape; deselect restores hub panels; no Angular compile errors; contrast of hub chrome (existing tokens, no colour-theme change in this task).
4. **Results:**
   - Stack up (`/` and `/api/health` 200): **PASS** - curl HTTP 200 on both.
   - `/waiter` loads with reservations + orders strip + collapse toggles: **PASS** - Puppeteer found `waiter-floor-reservations`, `waiter-floor-orders-strip`, both toggles.
   - Collapse prefs persist across reload: **PASS** - after toggle, `waiter-floor.panels.v1.*` keys present; reload restored collapsed reservations + expanded strip.
   - Table tap stays on `/waiter`; detail panel; strip/reservations hide; Open full orders present: **PASS** - script reported `escapeLinkPresentWhileSelected: true`; URL stayed on `/waiter`.
   - Deselect restores hub panels: **PASS** - close control restored reservations + strip; still on `/waiter` (overall script PASS).
   - Automated `test-waiter-floor.mjs`: **PASS** - exit 0, message: `PASS: Waiter floor hub - collapse toggles, table select stays on /waiter, deselect restores panels, pan/zoom persists (#530).`
   - Front compile (pos-front logs 15m): **PASS** - no TS/NG/bundle errors in window.
   - Contrast (hub panels / chrome): **PASS** - no colour/branding change in scope; smoke UI readable; no contrast FAIL observed.
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiters can stay on the floor hub without bouncing to `/staff/orders` for a table glance, which matches the service-hub goal. Collapse prefs and the secondary full-orders escape feel right for v1. Follow-ups in related issues (#530/#539/#545) already share this smoke path.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/waiter
8. **Relevant log excerpts:**
   - pos-front: no compile/error lines in `--since 15m` window.
   - pos-back during smoke (tenant 1): `GET /users/me` 200; `GET /floors` 200; `GET /tables/with-status` 200; `GET /reservations?...` 200; `GET /orders` 200.
