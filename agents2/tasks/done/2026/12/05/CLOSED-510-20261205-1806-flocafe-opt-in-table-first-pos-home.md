---
## Closing summary (TOP)

- **What happened:** Opt-in tenant setting for table-first POS home after login, verified on development.
- **What was done:** Added `staff_home_mode` (`dashboard` default | `tables_canvas`), Settings Navigation control, login/landing/sidebar brand routing to `/tables/canvas` when opted in, docs and smoke coverage.
- **What was tested:** Backend unit (2 passed), default brand home Puppeteer PASS, table-first smoke PASS, HTTP `/` 200, front build healthy - overall PASS.
- **Why closed:** All acceptance criteria passed; tester handed off CLOSED.
- **Closed at (UTC):** 2026-12-05 18:17
---

# FloCafe: opt-in table-first POS home

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/510
- **510**

## Status
- **Implemented** on `development` (agent 010).
- **Verified:** 2026-12-05T18:17:16Z (UTC) - overall PASS; renamed CLOSED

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

## Test report

- **Date/time (UTC):** 2026-12-05T18:16:29Z start → 2026-12-05T18:17:16Z end
- **Log window:** pos-back / pos-front ~2026-12-05T18:16:00Z–18:17:16Z (UTC)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay live); `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Backend `staff_home_mode` unit tests; default dashboard brand home; table-first login/brand/Home nav smoke; HTTP `/` smoke; current front build health

### Results
1. **Backend unit (`tests/test_staff_home_mode.py`):** PASS - `2 passed` in 1.66s via `docker exec pos-back python3 -m pytest … -q`
2. **Default brand home (`test:sidebar-brand-home`):** PASS - `PASS: sidebar POS brand navigates to /dashboard`
3. **Table-first smoke (`test:staff-home-mode`):** PASS - login landed on `/tables/canvas`; brand + Home assertions; mode restored to `dashboard`
4. **Manual Settings UI:** SKIP (optional; covered by API toggle in Puppeteer)
5. **HTTP smoke:** PASS - `curl` `http://127.0.0.1:14202/` → `200`
6. **Front logs (current):** PASS - after transient mid-edit failures (unrelated #511 kitchen pacing, cleared by 18:13:23Z), latest rebuilds `Application bundle generation complete` (18:14:09Z, 18:14:29Z); no current TS/bundle failure during this test window

### Overall: **PASS**

### Product owner feedback
Opt-in table-first home works as specified: default stays dashboard, and with `staff_home_mode=tables_canvas` staff land on the floor canvas while Home still opens the dashboard for checklist cards. Safe default and clear restore after the smoke test make this ready for owners who want floor-first POS without breaking others.

### URLs tested
1. http://127.0.0.1:14202/
2. http://127.0.0.1:14202/login (staff login during Puppeteer)
3. http://127.0.0.1:14202/dashboard (default brand home assertion)
4. http://127.0.0.1:14202/tables/canvas (table-first post-login landing)

### Relevant log excerpts
```
pos-back: PUT /tenant/settings status=200 (2026-12-05 18:17:03 / 18:17:13) tenant_id=1
pos-back: GET /tenant/settings status=200 during staff-home smoke
pos-front: Application bundle generation complete. [0.435 seconds] - 2026-12-05T18:14:29.051Z
pytest: 2 passed, 1 warning in 1.66s
Puppeteer: PASS: staff_home_mode tables_canvas login + brand; Home stays dashboard
```
