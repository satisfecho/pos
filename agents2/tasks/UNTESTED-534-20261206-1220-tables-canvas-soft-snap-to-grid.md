# Tables canvas: optional soft snap-to-grid with free placement

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/534
- **534**

## Status
Implemented on `development` (feature coder 010). Soft snap helper + setup-canvas chrome; Waiter floor unchanged.

## Problem / goal
On `/tables/canvas`, operators want tables to line up neatly without a hard grid that blocks organic layouts. Add **optional soft / magnetic snap**: ease into grid or neighbour align guides within a small threshold while dragging; outside the threshold keep free continuous placement. Hold a modifier (e.g. Alt) to disable snap for a drop. Optional toggle and grid size in canvas chrome. Light visual guides only while dragging. Persist exact saved `x`/`y` (snapped or free).

## High-level instructions for coder
- Work on **`development`**. Extend existing tables canvas drag logic; prefer a small snap helper over a new layout system.
- Soft snap while dragging tables (and décor if cheap): snap when near grid line or neighbour align; free drag otherwise.
- Modifier key (Alt/Option) disables snap for that drag. Canvas chrome: Snap on/off + optional grid size (e.g. 10/20/25 px).
- Visual feedback: faint grid or align guides only while dragging (or when snap on). Setup canvas only for v1 unless sharing with Waiter floor is trivial - never fight Waiter status colours.
- Saved positions remain exact coordinates after drop (snapped or free). Do not force migrate existing layouts.
- Smoke: drag near a grid line snaps; Alt-drag stays free; toggle off restores free drag; reload preserves positions; front build clean in `docker logs --since 10m pos-front`.

## Out of scope
- Hard lock-to-grid only mode as the sole behaviour.
- Changing seat counts, floor CRUD, or Waiter floor service themes (#531).

## What was implemented
- New helper `front/src/app/tables/table-floor-snap.util.ts` (+ Jasmine spec): soft snap to grid / neighbour centers within threshold; grid preferred unless align is clearly closer; Alt handled by caller.
- `/tables/canvas` chrome: Snap toggle + grid size select (10/20/25), prefs in `localStorage` key `tables-canvas.snap.v1` (default on, 20px). Canvas background grid size follows snap grid when enabled. SVG align/grid guides while dragging.
- Table and décor drag paths call soft snap then footprint clamp. Exact `x`/`y` still saved as left after drop.
- Docs: `docs/0051-table-groups-mvp.md`, `docs/0118-floor-decorations.md`, `docs/testing.md`. Handbook: `front/public/manual-usuario/content/en.html`, `es.html`. i18n: `TABLES.SNAP_TOGGLE` / `TABLES.SNAP_GRID_SIZE` in all locales.
- Smoke: `npm run test:tables-canvas-soft-snap --prefix front` (`front/scripts/test-tables-canvas-soft-snap.mjs`).

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` on amvara3 or local HAProxy port). Demo login for tenant 1.
2. Open `/tables/canvas`. Confirm snap toggle (`data-testid="tables-canvas-snap-toggle"`) is on by default and grid select is visible.
3. Drag a table near a grid line / empty area: position should ease onto the grid; faint guides may show while dragging. Hold **Alt** while dragging: position stays free. Toggle Snap **off**: free continuous drag. Reload: snap prefs persist; saved layout positions unchanged by migration.
4. Front build clean: `docker logs --since 10m pos-front` shows no TS/NG errors after the change.
5. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:tables-canvas-soft-snap --prefix front` (or host port 4202). Optional regression: `npm run test:tables-canvas-edge-drag --prefix front`.
6. Docs / handbook gate: `docs/0051-table-groups-mvp.md` (Soft snap #534), `docs/0118-floor-decorations.md`, `docs/testing.md` (`test:tables-canvas-soft-snap`), `front/public/manual-usuario/content/en.html` + `es.html` (Visual floor plan snap paragraph). Existing screenshot `front/public/manual-usuario/img/tables-canvas.png` still valid (chrome control added; no full recapture required for v1).
