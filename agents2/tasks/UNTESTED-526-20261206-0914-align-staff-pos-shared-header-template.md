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
