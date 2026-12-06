---
## Closing summary (TOP)

- **What happened:** Staff POS segment bar (Orders / Waiter Floor / Tables) jumped when switching routes because each page owned different header chrome.
- **What was done:** Shared `app-staff-pos-page-header` wraps a fixed toolbar slot plus projected title/actions on Orders, Waiter Floor, Tables list, and Tables canvas; Waiter floor outer padding that shifted the bar was removed.
- **What was tested:** Alignment smoke PASS (0px delta on slot/segment top/height across three routes); front bundle healthy; active segment + sidebar/fullscreen chrome OK; waiter-floor regression PASS.
- **Why closed:** All acceptance criteria passed; tester overall PASS with product-owner UX sign-off.
- **Closed at (UTC):** 2026-12-06 09:23
---

# Align staff POS top menu on one shared header template

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/526
- **526**

## Status
- **Implemented** on `development` (2026-12-06). Shared `app-staff-pos-page-header` wraps toolbar + title/actions for Orders, Waiter Floor, Tables list, and Tables canvas.

## Problem / goal
On pos-dev, switching between `/staff/orders`, `/waiter`, and `/tables/canvas` makes the staff segment bar (**Orders** / **Waiter Floor** / **Tables**) jump (vertical shift / different spacing). The bar should stay visually stable across those three screens.

Shared switcher already exists: `front/src/app/shared/staff-pos-toolbar.component.ts` (`app-staff-pos-toolbar`). Each page still owns its own header chrome (`page-header page-header--staff-flow` + toolbar + title/actions), with different second-row density, which likely causes the jump.

Related docs: `docs/0116-waiter-floor-design.md`, `docs/0111-staff-home-mode.md`, `docs/testing.md` (waiter-floor / tables canvas smokes).

## High-level instructions for coder
- Work on **`development`**. Reuse `StaffPosToolbarComponent`; do not invent a second switcher.
- Extract one shared staff POS page shell / header template used by Orders, Waiter Floor, and Tables canvas (and future staff floor siblings).
- Put `app-staff-pos-toolbar` in a fixed slot with identical padding/height on all three routes so the segment buttons do not move.
- Put page-specific title + actions in a second slot below (or beside) that does not change the toolbar's box model.
- Prefer shared CSS (one place for `page-header--staff-flow`) over copy-pasted styles per component.
- Optional: route-level wrapper/layout so the toolbar does not remount on every navigation (reduces flicker as well as jump).
- Out of scope: redesign of order list / floor canvas content; only shared top chrome alignment.
- Keep existing i18n keys (`NAV.ORDERS`, `NAV.WAITER_FLOOR`, `NAV.TABLES`, `STAFF_FLOW.*`).
- Acceptance: navigating Orders ↔ Waiter Floor ↔ Tables canvas keeps the segment at the same position and size; active segment still highlights; sidebar collapse + fullscreen stay on the shared toolbar; page-specific actions remain without shifting the toolbar.
- Smoke: Puppeteer or small script opening the three URLs and asserting toolbar `getBoundingClientRect().top` (and height) match within a small tolerance; also check front build logs after UI changes.

## Implementation notes
- New `front/src/app/shared/staff-pos-page-header.component.ts` (`app-staff-pos-page-header`): fixed `.staff-pos-toolbar-slot` (divider + spacing) + projected title/actions row; optional `[sticky]` for tables canvas.
- Wired: `orders`, `waiter-floor`, `tables-canvas`, `tables` (list sibling).
- Removed Waiter floor extra outer padding that shifted the bar vs sidebar `.main` padding.
- Docs: `docs/0116-waiter-floor-design.md`, `docs/0111-staff-home-mode.md`, `docs/testing.md`.
- Did not add a route-level layout (optional); remount flicker left for a later slice if needed.

## Testing instructions
1. Front build: confirm `docker logs --since 5m pos-front` shows a successful bundle (no TS/NG errors) after the shared header change.
2. Smoke (demo credentials in `.env`):
   ```bash
   BASE_URL=http://127.0.0.1:14202 node front/scripts/test-staff-pos-header-alignment.mjs
   ```
   Expect `PASS` with matching `slotTop` / `slotHeight` / `segmentTop` / `segmentHeight` across `/staff/orders`, `/waiter`, `/tables/canvas` (tolerance 2px).
3. Manual: log in as owner/admin, click Orders ↔ Waiter Floor ↔ Tables; segment bar should not jump; active segment highlights; sidebar collapse and fullscreen icons still work; page title/actions remain usable.
4. Optional regression: `BASE_URL=http://127.0.0.1:14202 npm run test:waiter-floor --prefix front` (or `node front/scripts/test-waiter-floor.mjs`).

## Test report

1. **Date/time (UTC):** 2026-12-06 09:22:16 start - 09:23:10 end. Log window: pos-front/pos-back ~09:16-09:23 UTC.
2. **Environment:** Docker Compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml` on amvara3. `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced). `HEADLESS=1`. Demo owner credentials from `.env`.
3. **What was tested:** Shared `app-staff-pos-page-header` toolbar slot alignment across Orders / Waiter Floor / Tables canvas; active segment + sidebar/fullscreen chrome; front bundle health; optional waiter-floor smoke; UI contrast on segment/title.
4. **Results:**
   - Front build healthy after shared header work: **PASS** - latest `Application bundle generation complete` at 09:21:50Z (earlier transient TS errors during parallel #527 edits cleared before verification).
   - Toolbar alignment smoke (`test-staff-pos-header-alignment.mjs`): **PASS** - orders/waiter/tables-canvas all `slotTop:32` `slotHeight:57` `segmentTop:33` `segmentHeight:42` (0px delta, tolerance 2px).
   - Active segment + chrome: **PASS** - each route highlights its segment (`segment-btn active`); toolbar actions present (`Hide main navigation`, `Enter fullscreen`); page titles present.
   - Contrast (staff header chrome): **PASS** - inactive segment text ~4.8:1 on white; page titles ~16.6:1 on header bg; active segment uses primary on light primary wash (design tokens).
   - Optional waiter-floor regression: **PASS** - `test-waiter-floor.mjs` PASS (read-only floor + tap to staff orders with `focusTableId`).
5. **Overall:** **PASS**
6. **Product owner feedback:** The Orders / Waiter Floor / Tables segment no longer jumps when switching staff POS screens; the shared header shell keeps the switcher box model stable. Sidebar collapse and fullscreen remain on the toolbar, and Waiter floor still routes into Orders correctly. Safe to close from a UX stability standpoint.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/staff/orders
   3. http://127.0.0.1:14202/waiter
   4. http://127.0.0.1:14202/tables/canvas
   5. http://127.0.0.1:14202/staff/orders?focusTableId=10&table=10 (waiter-floor follow-through)
8. **Relevant log excerpts:**
   ```
   # pos-front
   Application bundle generation complete. [1.100 seconds] - 2026-12-06T09:21:50.260Z
   Page reload sent to client(s).

   # alignment smoke stdout
   orders: { slotTop: 32, slotHeight: 57, segmentTop: 33, segmentHeight: 42 }
   waiter: { slotTop: 32, slotHeight: 57, segmentTop: 33, segmentHeight: 42 }
   tables-canvas: { slotTop: 32, slotHeight: 57, segmentTop: 33, segmentHeight: 42 }
   PASS: staff POS toolbar top/height aligned across Orders, Waiter Floor, Tables canvas.

   # waiter-floor smoke stdout
   PASS: Waiter floor read-only + reservations panel; tap opened staff orders with {
     focusTableId: '10', tableId: '10',
     after: 'http://127.0.0.1:14202/staff/orders?focusTableId=10&table=10'
   }
   ```
