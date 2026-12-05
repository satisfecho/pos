# FloCafe: opt-in table-first POS home

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/510
- **510**

## Status
- **Implemented** on `development` (agent 010). Awaiting tester.

## Problem / goal
Upstream inspiration (FloCafe): offer an **opt-in** staff home that opens on the floor / table map first (instead of the generic dashboard), so table-service restaurants can jump straight into seating and open checks.

Adaptation goal only - do not copy upstream code. Fit existing Satisfecho tables canvas (`/tables`, `/tables/canvas`), staff dashboard (`/dashboard`), auth landing / default routes, and tenant settings patterns. See `docs/0051-table-groups-mvp.md`, `docs/0103-owner-onboarding-checklist.md`, and tables-related smoke tests in `docs/testing.md`.

## What was done
- Tenant setting `staff_home_mode`: `dashboard` (default) | `tables_canvas` (migration `20261205181000_tenant_staff_home_mode.sql`).
- Settings → Navigation select; `GET/PUT /tenant/settings`.
- Login (and OTP login), landing redirect when already authenticated, and sidebar/mobile POS brand use table-first when opted in, tables module on, and role can open `/tables`.
- Sidebar **Home** stays `/dashboard` for onboarding / dashboard cards.
- Accountant still lands on `/reports`.
- Docs: `docs/0111-staff-home-mode.md`. Backend tests + Puppeteer `test:staff-home-mode`.

## Testing instructions
1. **Backend unit:** `docker exec pos-back python3 -m pytest tests/test_staff_home_mode.py -q` → expect 2 passed.
2. **Default brand home:** With `staff_home_mode=dashboard` (default), `BASE_URL=http://127.0.0.1:14202 npm run test:sidebar-brand-home --prefix front` (needs `LOGIN_*` / `DEMO_LOGIN_*`) → PASS brand → `/dashboard`.
3. **Table-first smoke:** `BASE_URL=http://127.0.0.1:14202 npm run test:staff-home-mode --prefix front` → login lands on `/tables/canvas`, brand href `/tables/canvas`, NAV Home stays `/dashboard`; mode restored after.
4. **Manual (optional):** Settings → Navigation → set Floor plan → save → logout/login → confirm canvas; set Dashboard again.
5. **HTTP smoke:** `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` → 200.
6. **Front logs:** No current `Application bundle generation failed` / TS errors after the change window.

## High-level instructions for coder
- Read issue #510 and current post-login / default staff route behaviour before designing.
- Prefer a **tenant-scoped setting** (sensible default: keep current dashboard home) so owners can opt into table-first / floor-plan landing without breaking non-table workflows.
- Wire the opt-in so staff with table access land on the floor plan or tables view after login / home navigation; preserve dashboard access via nav for onboarding checklist and other home cards.
- Do not invent a second parallel floor UI; reuse `/tables/canvas` (or the existing tables home) as the landing target.
- Keep multi-tenant isolation; no hard-coded tenant ids or secrets.
- Work on **`development`**. Add or extend smoke coverage (e.g. tables canvas / login landing Puppeteer) for the chosen slice.
- If product decisions (which roles, exact route) are unclear, choose a sensible default setting rather than parking unless a hard gate applies (`agents2/TASKS-README.md`).
- Do not paste upstream diffs, secrets, or PII into the task file or commits.
