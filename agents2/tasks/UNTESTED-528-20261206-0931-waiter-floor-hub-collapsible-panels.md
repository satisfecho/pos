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
