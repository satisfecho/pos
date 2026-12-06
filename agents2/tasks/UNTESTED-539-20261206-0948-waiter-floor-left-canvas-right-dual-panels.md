# Waiter floor: left canvas + right dual collapsible panels

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/539
- **539**

## Status
- **Implemented** 2026-12-06 (agent 010) - left canvas + right dual-panel rail; tenant-scoped collapse prefs; docs + smoke updated

## Problem / goal
On Waiter floor (`/waiter`), staff need a large floor map on the left and a right rail with two independently collapsible panels (Upcoming reservations + kitchen/orders strip). One panel should be open by default on first visit; later visits restore last expand/collapse. Narrow viewports stack map above panels.

Parent epic: #519. Coordinate with #528 (hub + table detail takeover of the side rail) and #530 (pan/zoom prefs). Design: `docs/0116-waiter-floor-design.md`.

## What changed
- Restructured `/waiter` hub: `waiter-floor-canvas` left, `waiter-floor-side-rail` right with stacked reservations + kitchen/orders panels (#539).
- Table selection still replaces the dual panels with table detail in the same rail (#528).
- Collapse prefs moved to tenant-scoped `WaiterFloorViewPreferenceService` keys `waiter-floor.panels.v1.t{tenant}.u{user|anon}`; first visit defaults reservations open / strip collapsed; legacy unscoped keys migrated once.
- Narrow viewport stacks map above rail; both collapsed → compact rail so the map stays large.
- Docs `docs/0116-waiter-floor-design.md` + i18n `WAITER_FLOOR.SIDE_RAIL_ARIA`; smoke `test:waiter-floor` asserts layout landmarks, defaults, and persistence.

## Testing instructions
1. Ensure stack is up (e.g. amvara3 HAProxy on `http://127.0.0.1:14202` or local `4202`).
2. Clear panel prefs in DevTools: remove `waiter-floor.panels.v1.*` and legacy `waiter-floor.reservationsCollapsed` / `waiter-floor.stripCollapsed`.
3. Log in as tenant-1 staff, open `/waiter`.
4. Confirm **left** floor canvas and **right** side rail with Upcoming reservations (expanded) and Kitchen/bar/orders (collapsed).
5. Expand/collapse each panel independently; both collapsed → thin rail, map still usable.
6. Reload `/waiter` and confirm collapse state restored (tenant-scoped `localStorage`).
7. Tap a table → detail in the side rail; reservations + strip hidden; Deselect restores dual panels.
8. Narrow the viewport (~900px) → map stacks above panels.
9. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (or port `4202`). Expect PASS for layout, defaults, persistence, table select/deselect, pan/zoom.
