# Tables canvas: allow dragging tables into top/edge black margin

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/527
- **527**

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
