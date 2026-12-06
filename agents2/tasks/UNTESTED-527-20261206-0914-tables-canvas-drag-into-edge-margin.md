# Tables canvas: allow dragging tables into top/edge black margin

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/527
- **527**

## Status
- **Implemented:** 2026-12-06 (agent 010)
- Replaced fixed 50px center clamp with shared footprint clamp (`CANVAS_EDGE_INSET = 8`) for tables and décor (drag, drop, tap-to-place, join dock, default placement).

## Problem / goal
On `/tables/canvas`, the black canvas-area looks fully usable, but tables cannot be dragged into the top band (and likely other edges). A hard barrier leaves empty black space that rejects table centers. Operators expect to place tables anywhere on the visible black floor.

Likely cause: drag/layout clamps table centers to a ~50px inset (`tables-canvas.component.ts` pointer/touch clamps; `table-floor-layout.util.ts` `CANVAS_EDGE = 50`). Decorations already use a looser inset (~20px), so walls/plants can sit closer to the edge than tables.

Related docs: `docs/0118-floor-decorations.md`, `docs/0051-table-groups-mvp.md`, `docs/0116-waiter-floor-design.md`, `docs/testing.md` (`test:tables` / canvas smokes).

## High-level instructions for coder
- Work on **`development`**. Prefer fixing clamp/footprint logic over a one-off CSS hack.
- Allow tables to use more (or all) of the visible canvas: lower/remove the fixed 50px center inset, or clamp by table footprint so the shape stays inside the viewBox.
- Keep only a small safety margin if needed so captions/QR chips are not clipped; document the chosen rule.
- Align decoration and table clamp rules so both feel consistent.
- Ensure autosave, join-proximity drag, and Waiter floor still behave with positions near the edges.
- Optional later: grow `FLOOR_CANVAS_HEIGHT` or make floor size configurable - out of scope unless needed; the immediate bug is the unused band inside the current black area.
- Acceptance: a table can be dragged into the upper black region that is empty today (and similarly toward other edges if the same clamp applies); shapes remain clearly visible inside the canvas; layout persists after reload; Waiter floor shows the same positions.
- Short note in tables / floor docs if the clamp rule changes.
- Smoke: `npm run test:tables` or existing canvas Puppeteer; otherwise a small drag-to-edge assertion. Check front build logs after UI changes.

## What changed
- `front/src/app/tables/table-floor-layout.util.ts`: `CANVAS_EDGE_INSET`, `clampCenterToCanvas`, `clampTableCenterToCanvas`; dock + default placement use footprint clamp.
- `front/src/app/tables/tables-canvas.component.ts`: all table/décor place + drag paths use the shared helpers.
- Docs: `docs/0051-table-groups-mvp.md`, `docs/0118-floor-decorations.md`, `docs/testing.md`.
- Smoke: `front/scripts/test-tables-canvas-edge-drag.mjs` / `npm run test:tables-canvas-edge-drag`.

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` on amvara3 or local HAProxy port). Demo tables seeded for tenant 1.
2. Run: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-tables-canvas-edge-drag.mjs` (needs `LOGIN_EMAIL`/`LOGIN_PASSWORD` or `DEMO_*` from `.env`). Expect PASS with center Y below 50.
3. Manual: open `/tables/canvas`, drag a table into the top black band; shape should sit near the edge (not stop ~50px short of the center). Reload; position persists. Check `/waiter` shows the same layout.
4. Optional: drag a wall/plant to the same edge; should feel consistent with tables.
5. Front build: `docker logs --since 10m pos-front` should show successful bundle (no TS errors).
