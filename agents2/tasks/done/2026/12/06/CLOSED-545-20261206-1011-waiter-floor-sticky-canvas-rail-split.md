---
## Closing summary (TOP)

- **What happened:** Wide `/waiter` hub resized canvas vs rail when collapsing reservations or kitchen panels, so the floor map jumped.
- **What was done:** Sticky ~60/40 canvas/rail split kept column geometry stable across collapse and table-detail takeover; design doc and `test-waiter-floor.mjs` sticky assertions updated.
- **What was tested:** Manual wide/narrow checks plus full `test-waiter-floor.mjs` on amvara3 (`127.0.0.1:14202`) - sticky widths, rail takeover, stacked layout all PASS.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-06 14:52
---

# Waiter floor: sticky canvas/rail split (stop jump on panel collapse)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/545
- **545**

## Status
- **Implemented** 2026-12-06 (agent 010) - verified on `development` (commit `30ee52c59`); no further product code changes needed this pass. Docs + `test:waiter-floor` cover sticky split.

## Problem / goal
On `/waiter`, collapsing or expanding the reservations and/or kitchen/orders panels changes the canvas vs side-rail column widths, so the floor map jumps. Wide viewports should keep a sticky split (~60% canvas + ~40% rail). Collapse only changes content inside the rail (thin headers / empty state), not the column geometry. Table-detail takeover stays inside the rail without resizing the canvas column. Narrow/stacked layout stays as today.

Related: #528 / #539 (dual collapsible panels). Design: `docs/0116-waiter-floor-design.md`.

## What changed
- Wide `/waiter` hub keeps a stable ~60/40 canvas/rail column ratio across both open, one collapsed, and both collapsed.
- Collapse only changes content inside the rail; table-detail takeover uses the same rail width (no canvas reflow).
- Narrow/stacked breakpoint behavior left unchanged in spirit.
- Updated `docs/0116-waiter-floor-design.md` sticky-split rule.
- Extended `front/scripts/test-waiter-floor.mjs` to assert stable hub column widths across collapse toggles.

## Testing instructions
1. Ensure stack is up (e.g. amvara3 HAProxy `http://127.0.0.1:14202` or local `4202`).
2. Log in as tenant-1 staff, open `/waiter` on a wide viewport (~1280px+).
3. Note canvas and rail widths; collapse/expand Upcoming reservations and Kitchen/bar/orders (one and both).
4. Confirm column widths stay the same; only rail inner content shrinks/grows; floor map does not jump.
5. Select a table → detail in the rail; confirm canvas width unchanged.
6. Narrow viewport (~900px) → stacked layout still works.
7. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/test-waiter-floor.mjs` - expect PASS including sticky split assertions.

## Test report

1. **Date/time (UTC):** 2026-12-06T14:51:02Z start to 2026-12-06T14:51:57Z end. Log window: ~14:51-14:52 UTC.
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`); `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `16ec89588`; Chromium `/usr/bin/chromium-browser`; `HEADLESS=1`.
3. **What was tested:** Sticky ~60/40 canvas/rail on wide `/waiter` across panel collapse; table-detail rail takeover without canvas reflow; narrow/stacked layout; automated `test-waiter-floor.mjs` sticky assertions (#545). Contrast N/A (layout geometry only, no colour/chrome change in scope).
4. **Results:**
   - Wide sticky widths across collapse (one/both): **PASS** - `Sticky canvas/rail widths OK (#545): { canvas: 578, rail: 386 }` (delta ≤8px in script).
   - Collapse only inner rail content / floor map does not jump: **PASS** - same hub column widths before/after both-collapsed in `test-waiter-floor.mjs`.
   - Table select → detail in rail, canvas width unchanged: **PASS** - wide before/after select both `{ canvas: 650, rail: 434 }` (delta 0); `waiter-floor-table-detail` present; URL stayed `/waiter`.
   - Narrow ~900px stacked layout: **PASS** - `{ canvas: 596, rail: 596, stacked: true }` both panels usable.
   - Automated suite exit 0: **PASS** - full `node front/scripts/test-waiter-floor.mjs` PASS (sticky line included).
5. **Overall:** **PASS**
6. **Product owner feedback:** Collapsing reservations and kitchen/orders no longer resizes the floor map; the rail keeps its column and only the inner panels shrink. Table detail stays in that same rail width, and the narrow stacked layout still works. Feels stable for day-to-day floor use.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/waiter
8. **Relevant log excerpts:**
   - `pos-back`: `GET /tables/with-status` 200 during floor load; no 5xx in window.
   - `pos-front`: no TS/NG build errors in the test window.
   - Puppeteer: `PASS: Waiter floor hub - collapse toggles...` exit 0; supplemental script `PASS_SELECT_WIDTHS` / `PASS_NARROW`.

