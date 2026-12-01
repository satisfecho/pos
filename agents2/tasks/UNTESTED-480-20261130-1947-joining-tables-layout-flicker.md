# Bug: joining tables makes table layout flicker

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/480
- **480**

## Status
- **WIP → UNTESTED** - recovered onto `development` and re-verified (2026-12-01T00:58:20Z)
- **TESTING → WIP** - test FAIL 2026-12-01T00:46:27Z (fix not on `development`)
- **TESTING** - tester started 2026-12-01T00:45:24Z
- **WIP → UNTESTED** - implemented on `development` (2026-11-30T20:00:40Z) - later lost to autoshelve

## Problem / goal
When staff join tables, an HTML hint explaining the join is inserted (and later hidden). That layout shift moves the canvas enough that tables appear unjoined again, which re-triggers the hint - causing flicker. Fix so joining tables does not change canvas layout or undo the join visually.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/480.
- Find the join-tables hint in the tables / tables-canvas UI and stop it from causing document or canvas reflow (e.g. reserve space, overlay without shifting layout, or avoid insert/remove cycles that move the canvas).
- Confirm joining stays stable: after join, tables stay joined and the canvas does not bounce.
- Work on **`development`**. Prefer a small front-only fix. Update CHANGELOG if user-visible.
- Smoke: open tables layout, join two tables, watch for flicker / unintended unjoin. Add or extend a Puppeteer check if practical.

## What was done
- Root cause: overlap-layout hint insert/remove above the floor canvas shifted `.canvas-area` under the pointer during drag-to-join (`getBoundingClientRect` / SVG CTM), so tables looked unjoined and the hint toggled (flicker).
- **Recovery (2026-12-01):** Prior implementation lived only on autoshelve `wip/agent-host-autoshelve-20261130T2006Z` (`4d7445dfc`) and was never on `development`. Restored the same front fix onto current `development` (canvas blob still matched pre-fix base `b73e61e67`).
- Fix in `front/src/app/tables/tables-canvas.component.ts`:
  - Fixed-height `.canvas-status-hints` strip; overlap banner `position: absolute` so it never grows the strip.
  - Hide overlap banner while a table drag is active (`tableDragActive` / `showLayoutOverlapHint` / `setTableDragging`).
- Docs: `docs/0051-table-groups-mvp.md`, `docs/testing.md`, CHANGELOG `[Unreleased]` Fixed.
- Puppeteer: `npm run test:tables-join-hint-layout` (`front/scripts/test-tables-join-hint-layout.mjs`) - PASS via `pos-node-chrome:local` (canvas top 319 → 319, strip height 24px). Front rebuild: `tables-canvas-component` bundle OK, no TS/NG errors.

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` via HAProxy). Valid staff login for tenant 1.
2. Open `/tables/canvas`. Confirm join hint strip (`.canvas-status-hints`) is present and does not jump when selecting tables.
3. Drag one free table onto another until overlap highlight; hold briefly; release and confirm Join. Canvas must not bounce; join dialog should appear; after confirm, tables stay joined.
4. Optional: leave two tables overlapping without joining - overlap banner may show, but floor canvas Y position must not shift.
5. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:tables-join-hint-layout --prefix front` (or run the same script in `pos-node-chrome:local` with `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium` and `BASE_URL=http://haproxy:4202` on `pos2_net`). Expect PASS: canvas top stable; symbols `canvas-status-hints` / `showLayoutOverlapHint` present on `development`.
6. Front logs: no TS/NG build errors after the canvas change.
7. Confirm the fix is on the branch under test (`rg canvas-status-hints front/src/app/tables/tables-canvas.component.ts` and `ls front/scripts/test-tables-join-hint-layout.mjs`).

## Test report

1. **Date/time (UTC):** 2026-12-01T00:45:24Z start - 2026-12-01T00:46:27Z end. Log window: `docker logs --since 30m pos-front`.
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202` (HAProxy); branch `development` @ `5ce4fc4e9`.
3. **What was tested:** Join-hint / overlap-banner layout stability on `/tables/canvas` (criteria 1-6 from Testing instructions).
4. **Results:**
   - App up / home 200: **PASS** - `curl http://127.0.0.1:14202/` → 200; `/tables/canvas` → 200.
   - Hint strip fixed-height / no canvas jump: **FAIL** - on `development`, overlap hint is still a conditional block sibling that inserts/removes in normal flow (`tables-canvas.component.ts` ~129-132). Symbols from the claimed fix (`canvas-status-hints`, `showLayoutOverlapHint`, `tableDragActive`) are **absent**. They exist only on autoshelve branch `wip/agent-host-autoshelve-20261130T2006Z` (commit `4d7445dfc`), which is **not** an ancestor of current `development` (`merge-base --is-ancestor` exit 1).
   - Drag-to-join without bounce: **FAIL** - claimed front fix not present on the branch under test; cannot verify a shipped layout-stable join path.
   - Overlap without join (canvas Y stable): **FAIL** - same; current `@if (layoutOverlapPairs().length > 0)` still mounts/unmounts the hint in document flow.
   - Automated `test:tables-join-hint-layout`: **FAIL** - `front/scripts/test-tables-join-hint-layout.mjs` missing; no `test:tables-join-hint-layout` script in `front/package.json` on `development` (script exists only on the autoshelve branch).
   - Front logs no TS/NG for this change: **PASS** (narrow) - latest `pos-front` shows `Application bundle generation complete` after 00:29:47Z; earlier TS2551 `floor_surcharge_percent` errors are from unrelated #482 work, not this canvas change (which is not on the tree).
5. **Overall:** **FAIL** - implementation and Puppeteer check were never landed on `development`; work was autoshelved away during git-sync. Coder must recover the canvas + script changes from `wip/agent-host-autoshelve-20261130T2006Z` (or re-apply), commit on `development`, then return task to **UNTESTED**.
6. **Product owner feedback:** The bug description matches the current code path (conditional overlap hint in normal flow). The fix appears to have been written once, then lost to an agent-host autoshelve, so staff still get flicker until that change is properly committed. Recover and re-queue for test; do not treat the UNTESTED notes as proof the code is live.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/tables/canvas
8. **Relevant log excerpts:**
   ```
   Application bundle generation complete. [2.451 seconds] - 2026-12-01T00:29:47.184Z
   Application bundle generation complete. [0.411 seconds] - 2026-12-01T00:31:31.145Z
   Application bundle generation complete. [3.090 seconds] - 2026-12-01T00:31:54.219Z
   # earlier unrelated #482 noise:
   TS2551: Property 'floor_surcharge_percent' does not exist on type 'Order'.
   ```
   Evidence of missing ship: `ls front/scripts/test-tables-join-hint-layout.mjs` → No such file; `rg canvas-status-hints front/src/app/tables/tables-canvas.component.ts` → no matches on `development`.
