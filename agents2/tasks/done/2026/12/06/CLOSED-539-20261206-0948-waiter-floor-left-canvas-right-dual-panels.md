---
## Closing summary (TOP)

- **What happened:** Waiter floor hub was restructured so the map sits large on the left with a right rail of two independently collapsible panels (Upcoming reservations + kitchen/orders).
- **What was done:** Left canvas + right dual-panel rail with tenant-scoped collapse prefs (first visit: reservations open / strip collapsed), table-detail rail takeover (#528), narrow stack layout, docs/i18n, and smoke coverage.
- **What was tested:** Manual + automated `test-waiter-floor.mjs` on amvara3 (`127.0.0.1:14202`) - layout landmarks, defaults, persistence, select/deselect, narrow stack; overall **PASS**.
- **Why closed:** All acceptance criteria passed; tester reported PASS.
- **Closed at (UTC):** 2026-12-06 14:12
---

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

## Test report

1. **Date/time (UTC):** 2026-12-06 14:11:31 - 14:12:26 UTC. Log window: `docker logs --since 2026-12-06T14:11:31Z`.
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + HAProxy `127.0.0.1:14202`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced).
3. **What was tested:** #539 left canvas + right dual collapsible panels - first-visit defaults, independent collapse + persistence, table select/deselect rail takeover, narrow stack (~900px), automated `test-waiter-floor.mjs`.
4. **Results:**
   - Stack reachable on 14202: **PASS** - `curl` 200; containers up.
   - Clear prefs + first visit defaults (reservations open / strip collapsed): **PASS** - smoke clears `waiter-floor.panels.v1.*` + legacy keys; asserts defaults.
   - Left canvas + right dual-panel rail landmarks: **PASS** - smoke `waiter-floor-canvas` / `waiter-floor-side-rail` layout OK.
   - Independent expand/collapse; both collapsed keeps map usable: **PASS** - smoke collapse toggles + sticky widths (`canvas: 578`, `rail: 386`).
   - Reload restores tenant-scoped prefs: **PASS** - smoke asserts `waiter-floor.panels.v1.*` restore after reload.
   - Table select → detail; deselect restores dual panels: **PASS** - smoke table select stays on `/waiter`, hub panels hidden while selected, deselect restores.
   - Narrow viewport (~900px) stacks map above rail: **PASS** - supplemental Puppeteer: wide `sideBySide: true`; at 900px `stacked: true` (railTop 753 > canvasBottom 741).
   - Automated `test-waiter-floor.mjs`: **PASS** - exit 0; layout/defaults/persistence/pan-zoom covered.
   - Contrast (layout-focused, no colour/theme change in this task): **PASS** - no unreadable chrome observed during hub/table-detail flows; no colour regression in this scope.
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiter floor hub matches the design intent: large map on the left, two independently collapsible right panels with sensible first-visit defaults and persistence. Table detail correctly takes over the rail and restores the dual panels on deselect; narrow screens stack cleanly.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/login`
   2. `http://127.0.0.1:14202/waiter`
8. **Relevant log excerpts:** No front/back error lines in the UTC window. Sample access during smoke: `GET /api/tables/with-status` 200, `GET /api/orders` 200, `GET /api/waiting-list` 200, `GET /users/me` 200. Automated smoke summary: `PASS: Waiter floor hub - collapse toggles, table select stays on /waiter, ... deselect restores panels, ... pan/zoom persists (#530).`
