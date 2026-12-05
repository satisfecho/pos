# Waiter default home opens Waiter floor

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/523
- **523**

## Status
Implemented on `development`. FEAT → WIP → UNTESTED.

## Problem / goal
After Waiter floor MVP (#520), waiter / floor roles should land on the **Waiter floor** by default after login so service starts in one step. Relates to tenant `staff_home_mode` (#510 / `docs/0111-staff-home-mode.md`) and epic #519.

## High-level instructions for coder
- Depend on / land with Waiter floor MVP route from #520; if the module is missing, keep a safe existing home fallback.
- Extend or map `staff_home_mode` (or role default) so waiter-capable roles open Waiter floor after login / brand home when enabled.
- Owner/admin paths stay dashboard or setup floor unless configured otherwise; do not force all roles onto Waiter floor.
- Smoke: waiter credentials land on Waiter floor; owner path unchanged unless configured.
- Docs + CHANGELOG as needed; work on **development**.

## Implementation notes
- Restored Waiter floor MVP `/waiter` from host autoshelve (`wip/agent-host-autoshelve-20261205T2226Z`) because uncommitted #520 work was not on `development` (dependency for this task).
- Extended `staff_home_mode` with **`waiter_floor`** (login / brand → `/waiter` when Tables module + table role; else `/dashboard`).
- With **`tables_canvas`**, waiter/receptionist land on `/waiter`; owner/admin keep `/tables/canvas`. Default remains **`dashboard`**.
- Settings → Navigation option + i18n; backend validation accepts the new value.
- Docs: `docs/0111-staff-home-mode.md`, `docs/0116-waiter-floor-design.md`, `docs/testing.md`, CHANGELOG.

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` or `4202`).
2. Settings → Navigation: set **Staff home after login** to **Waiter floor**, save. Logout and login as owner/admin or waiter with tables access → land on `/waiter`. Brand home also → `/waiter`. Sidebar **Home** still → `/dashboard`.
3. Set mode back to **Dashboard**: login lands on `/dashboard` (owner path unchanged when not configured for floor home).
4. Optional: set **Floor plan (tables canvas)**; login as waiter/receptionist → `/waiter`; as owner/admin → `/tables/canvas`.
5. Smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-staff-home-waiter-floor.mjs` (or `npm run test:staff-home-waiter-floor --prefix front`). Expect PASS.
6. Related: `node front/scripts/test-waiter-floor.mjs` and `node front/scripts/test-landing-version.mjs` should PASS.
7. Front logs: no TS/NG compile errors (`docker logs --since 10m pos-front`).
