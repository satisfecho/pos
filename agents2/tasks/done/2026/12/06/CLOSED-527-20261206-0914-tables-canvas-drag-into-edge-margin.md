---
## Closing summary (TOP)

- **What happened:** On `/tables/canvas`, a hard ~50px center clamp left unused black edge bands that rejected table centers.
- **What was done:** Replaced the fixed clamp with shared footprint clamp (`CANVAS_EDGE_INSET = 8`) for tables and décor across drag, drop, tap-to-place, join dock, and default placement; docs and edge-drag smoke updated.
- **What was tested:** Edge drag smoke PASS (center Y=38); reload persistence and Waiter floor sync PASS; front bundle healthy.
- **Why closed:** All acceptance criteria passed; tester overall PASS with product-owner sign-off.
- **Closed at (UTC):** 2026-12-06 09:42
---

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

## Test report

- **Date/time (UTC):** 2026-12-06T09:41:06Z start; finished ~2026-12-06T09:41:51Z. Log window: ~09:33–09:42 UTC.
- **Environment:** amvara3 stack `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay as deployed); `BASE_URL=http://127.0.0.1:14202`; branch `development`; tenant 1 demo credentials from `.env`.
- **What was tested:** Edge drag smoke (`test-tables-canvas-edge-drag.mjs`); reload persistence of near-top position; `/waiter` same layout; front bundle health.

### Results
1. **Edge drag Y < 50:** **PASS** - Puppeteer: center reached Y=38.0 (old barrier 50; before ~273.7). Script exit 0 / `PASS`.
2. **Persist after reload:** **PASS** - afterDrag minY=38; afterReload minY=38; autosave `PUT /tables/*` and `PUT /floors/3` → 200.
3. **Waiter floor same positions:** **PASS** - `/waiter` 11 `g.table-group`, minY=38 matching canvas.
4. **Décor edge consistency (optional):** **N/A** - not run; shared `CANVAS_EDGE_INSET` / `clampCenterToCanvas` already used for décor paths.
5. **Front build clean:** **PASS** - latest `Application bundle generation complete` at 2026-12-06T09:40:24.393Z. Transient unrelated TS errors (WaiterFloorComponent prefs / #530 WIP) around 09:38:45–47 recovered before this test window; no tables-canvas compile failure at test time.
6. **Contrast (UI colours):** **N/A** - clamp/layout change only; no colour/chrome edits.

### Overall: **PASS**

### Product owner feedback
Operators can finally place tables in the top black band that used to feel wasted. Footprint clamp with an 8px inset keeps shapes on-canvas without the old 50px dead zone, and Waiter floor stays in sync after autosave. Ready to close from a product perspective.

### URLs tested
1. http://127.0.0.1:14202/login?tenant=1
2. http://127.0.0.1:14202/tables/canvas
3. http://127.0.0.1:14202/waiter

### Relevant log excerpts
```
# Edge smoke
OK: table center reached Y=38.0 (old barrier was 50; before 273.7)
PASS

# Autosave after edge place (pos-back)
PUT /tables/11 ... status=200
PUT /floors/3 ... status=200
GET /tables/with-status status=200

# pos-front (healthy at test time)
Application bundle generation complete. [1.166 seconds] - 2026-12-06T09:40:24.393Z
```
