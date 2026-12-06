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
