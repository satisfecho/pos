---
## Closing summary (TOP)

- **What happened:** Waiter-capable staff needed a configurable default home that opens Waiter floor after login (#523).
- **What was done:** Restored Waiter floor `/waiter` dependency, added `staff_home_mode=waiter_floor` (login/brand → `/waiter` with fallback), Settings Navigation option + i18n, backend validation, and docs/CHANGELOG.
- **What was tested:** Puppeteer `test-staff-home-waiter-floor`, `test-waiter-floor`, `test-landing-version` all PASS; login/brand land on `/waiter` when configured; dashboard restore and front build OK.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-05 22:57
---

# Waiter default home opens Waiter floor

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/523
- **523**

## Status
Verified on `development`. FEAT → WIP → UNTESTED → TESTING → CLOSED (PASS).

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

## Test report

1. **Date/time (UTC):** Start 2026-12-05 22:55:34 UTC; finished 2026-12-05 22:57:23 UTC. Log window: `docker logs --since 2026-12-05T22:55:00Z`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced via `./scripts/git-sync-development.sh`). `HEADLESS=1`, `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`. Demo owner login (tenant 1).
3. **What was tested:** Settings → Navigation **Staff home after login** includes **Waiter floor**; `staff_home_mode=waiter_floor` login + brand → `/waiter`, sidebar Home stays `/dashboard`; restore to **Dashboard** login → `/dashboard`; Puppeteer `test-staff-home-waiter-floor.mjs`, `test-waiter-floor.mjs`, `test-landing-version.mjs`; front compile health. Optional `tables_canvas` role split not exercised (optional). Contrast N/A (no colour/chrome change).
4. **Results:**
   - App health `/` and `/api/health` HTTP 200: **PASS**
   - Settings Navigation tab shows `waiter_floor` option ("Waiter floor (service plan)"): **PASS** (`data-testid=settings-staff-home-mode`)
   - After `waiter_floor`, login lands on `/waiter`; brand href `/waiter`; Home nav `/dashboard`: **PASS** (`test-staff-home-waiter-floor` EXIT 0)
   - Mode restored to dashboard; subsequent login lands on `/dashboard`: **PASS** (smoke restore + UI login URL)
   - `test-waiter-floor.mjs`: **PASS** (read-only floor → staff orders)
   - `test-landing-version.mjs`: **PASS** (landing + demo card + sidebar; includes `/waiter` sublink)
   - Front logs: transient unrelated `Decorationhape` / `floor-decoration.util` failure at 22:55:04Z (FEAT-524 WIP noise) then **Application bundle generation complete** at 22:55:07Z; no lasting TS/NG failure for #523: **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiter floor as staff home works as configured: owners with tables access land on `/waiter` when the mode is set, brand home follows, and the Dashboard Home link stays explicit. Settings copy and i18n for the new option are present. Ready for closer archive.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
   3. `http://127.0.0.1:14202/login?tenant=1`
   4. `http://127.0.0.1:14202/waiter` (post-login with `waiter_floor`)
   5. `http://127.0.0.1:14202/staff/orders` (brand href check; waiter-floor tap target)
   6. `http://127.0.0.1:14202/dashboard` (default mode / Home)
   7. `http://127.0.0.1:14202/settings` (Navigation tab)
8. **Relevant log excerpts:**
```
OK: login landed on /waiter
PASS: staff_home_mode waiter_floor login + brand; Home stays dashboard
Restored staff_home_mode to dashboard
PASS: Waiter floor read-only; tap opened staff orders with { focusOrder: '445', ... after: '.../staff/orders?focusOrder=445&table=11' }
>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.
Application bundle generation complete. [2.987 seconds] - 2026-12-05T22:55:07.493Z
```
