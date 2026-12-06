# Waiter floor hub: collapsible reservations + kitchen/bar/orders strip; table tap stays on /waiter

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/528
- **528**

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
