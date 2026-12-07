---
## Closing summary (TOP)

- **What happened:** Optional soft snap-to-grid on `/tables/canvas` was implemented so operators can align tables magnetically while keeping free placement.
- **What was done:** Soft snap helper, canvas chrome (toggle + grid size prefs), drag guides for tables/décor, docs/handbook/i18n, and Puppeteer smoke `test:tables-canvas-soft-snap`.
- **What was tested:** Soft snap, Alt free-drag, snap-off prefs, front build clean, soft-snap + edge-drag smokes, docs/handbook gate - overall PASS.
- **Why closed:** All acceptance criteria passed; tester handed off as CLOSED.
- **Closed at (UTC):** 2026-12-06 17:44
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-06 17:43:00 UTC; end 2026-12-06 17:44:30 UTC. Log window: `docker logs --since 30m pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced). Headless Chromium via `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`. Demo login tenant 1.
3. **What was tested:** Soft snap chrome (default on + grid select), magnetic snap near grid, Alt free-drag, snap-off free drag + localStorage prefs, front build clean, `test:tables-canvas-soft-snap`, optional `test:tables-canvas-edge-drag`, docs/handbook gate + screenshot presence, UI contrast on new chrome.
4. **Results:**
   - Snap toggle default on + grid select visible: **PASS** - Puppeteer step 2 `OK: snap chrome visible`; live URL had `active` toggle + `[data-testid="tables-canvas-snap-grid"]`.
   - Soft snap near grid / Alt free / toggle off + prefs: **PASS** - `test-tables-canvas-soft-snap.mjs` steps 3-5 (snapped `(900,700)`, Alt free `(906.5,705.5)`, free `(811.25,533.75)` prefs persisted); script overall **PASS**.
   - Front build clean: **PASS** - `docker logs --since 30m pos-front` no TS/NG / bundle failure lines.
   - Automated soft-snap smoke: **PASS** - `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-tables-canvas-soft-snap.mjs` → `PASS`.
   - Optional edge-drag regression: **PASS** - `test-tables-canvas-edge-drag.mjs` → `PASS` (Y=38.0).
   - Docs / handbook gate: **PASS** - Soft snap paragraphs in `docs/0051-table-groups-mvp.md`, `docs/0118-floor-decorations.md`, `docs/testing.md`; en/es handbook snap text present; `front/public/manual-usuario/img/tables-canvas.png` exists (121695 bytes).
   - Contrast (new chrome): **PASS** - active snap icon vs chrome bg ~3.97:1 (UI chrome AA ≥3:1); grid select text ~16.6:1.
5. **Overall:** **PASS**
6. **Product owner feedback:** Soft snap on `/tables/canvas` behaves as specified: magnetic by default, Alt and toggle restore free placement, prefs stick across reload. Docs and handbook cover the feature; no recapture needed for v1. Ready to close #534 from a verification standpoint.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/tables/canvas
8. **Relevant log excerpts:** Soft-snap script: `OK: snap chrome visible` / `OK: helper snapped to (900, 700)` / `OK: Alt free (906.5, 705.5) vs snapped (900, 700)` / `OK: free at (811.25, 533.75); prefs persisted` / `PASS`. Edge-drag: `OK: table center reached Y=38.0` / `PASS`. `pos-front` 30m window: no TS/NG error matches.
