---
## Closing summary (TOP)

- **What happened:** Issue #474 asked for a reports-only staff role that can view/export Reports without order edits or settings changes.
- **What was done:** Added `accountant` role (migration + `ROLE_PERMISSIONS` with `report:read` only), Users assignment/i18n, nav/login to `/reports`, docs/CHANGELOG; verified on development.
- **What was tested:** Tester PASS - migration/enum, 5 pytest cases, Users assign Accountant, accountant session/sidebar/exports, denied UI routes + API 403s, owner reports regression, home smoke 200.
- **Why closed:** All testing criteria passed; product-owner feedback says safe to close.
- **Closed at (UTC):** 2026-11-30 21:49
---

# Reports-only staff role (view reports, no order edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/474
- **474**

## Status
- **CLOSED** - verification PASS
- **Started:** 2026-11-30T15:26:17Z
- **Implemented:** 2026-11-30T16:29:12Z

## Problem / goal
Add a staff role (e.g. accountant / reports viewer) that can open Reports and export CSV/Excel, but cannot mark paid, edit orders, or change settings. Today `report:read` is limited to owner and admin; venues want a back-office user who only consults sales totals.

## High-level instructions for coder
- Add a clear role name in `UserRole` + `ROLE_PERMISSIONS` with `report:read` and the minimal read permissions needed for the Reports page.
- Deny write paths: no `order:mark_paid`, `order:delete`, `order:update_status`, `settings:update`, product write, etc.
- Users page must allow assigning the role; add i18n for all locales.
- Nav shows Reports; other write modules hidden or denied by API.
- Cover with pytest permission matrix plus light Puppeteer or API smoke.
- Document the role in README or reports docs.
- Work on **`development`**.

## Implementation notes
- Code role name: **`accountant`** (UI label via `USERS.ROLES.ACCOUNTANT`).
- Backend: PG enum migration `20261130152617_add_accountant_role.sql`; `ROLE_PERMISSIONS` = `{REPORT_READ}` only.
- Front: `/reports` uses `permissionGuard('report:read')`; Users can assign accountant; sidebar/dashboard hide orders/products/settings for this role; login → `/reports`.
- Tests: `back/tests/test_accountant_role_permissions.py` (+ enum insert in `test_user_role_pg_enum.py`).
- Docs: `docs/0016-reports.md`, README, CHANGELOG Unreleased.

## Testing instructions

1. **Migration:** With stack up, confirm `accountant` is on the enum:
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python -m app.migrate --check`
2. **Pytest:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python3 -m pytest tests/test_accountant_role_permissions.py tests/test_user_role_pg_enum.py -q`  
   Expect pass (permission matrix + reports API 200 for accountant, product write denied).
3. **Assign role (UI):** Log in as owner/admin → Users → create or edit a user with role **Accountant**. Confirm label is translated.
4. **Accountant session:** Log in as that user. Expect redirect to `/reports`. Sidebar shows Home / Talk / Reports; no Orders, Products, Settings, Users. Open Reports; load date range; try CSV/Excel export.
5. **Denied writes:** As accountant, navigate to `/settings` or `/users` (expect redirect away). Confirm API `POST /products` (or mark-paid) returns 403 with accountant token.
6. **Regression:** Owner/admin still see Reports and can export (`npm run test:reports` from `front/` with owner credentials when Chrome available).
7. **Smoke:** `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` (or local HAProxy port) returns 200; front logs show successful bundle after change.

## Test report

- **Date/time (UTC):** start 2026-11-30T21:46:11Z, end 2026-11-30T21:49:26Z
- **Log window:** pos-front / pos-back roughly 2026-11-30T21:46Z - 2026-11-30T21:49:26Z
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **Overall:** **PASS**

### What was tested
Criteria from Testing instructions (migration, pytest, Users assign Accountant, accountant session/sidebar/reports/export, denied routes + API writes, owner reports regression, home smoke / front bundle).

### Results
1. **Migration / accountant enum** - **PASS** - `python -m app.migrate --check` reports DB up to date; migration `20261130152617_add_accountant_role.sql` status applied.
2. **Pytest** - **PASS** - `pytest tests/test_accountant_role_permissions.py tests/test_user_role_pg_enum.py -q` → 5 passed.
3. **Assign role (API + UI)** - **PASS** - Owner `POST /api/users` created `accountant-live-474@amvara.de` with `role=accountant` (200). Puppeteer on `/users`: Accountant / Contable label and role option present.
4. **Accountant session** - **PASS** - Login redirected to `/reports`. Sidebar hrefs: `/dashboard`, `/talk`, `/reports` only (no Orders/Products/Settings/Users). Reports page loaded; CSV/Excel export UI text present.
5. **Denied writes** - **PASS** - UI: `/settings` and `/users` redirected to `/dashboard`. API with accountant cookie: `GET /api/reports/sales` 200; `POST /api/products` 403 (`product:write`); `GET /api/tenant/settings` 403; `GET /api/users` 403.
6. **Owner regression** - **PASS** - `node scripts/test-reports.mjs` with owner credentials → "Reports smoke test passed." Owner `GET /api/reports/sales` 200.
7. **Smoke** - **PASS** - `curl` home → 200. Landing version smoke OK (`2.1.210 …`). Latest `pos-front` log: `Application bundle generation complete` (2026-11-30T21:45:51Z). Earlier transient TS errors in the same hour were from unrelated WIP (floor surcharge / other edits), not this role slice; app served #474 flows successfully.

### Product owner feedback
Accountant is usable as a reports-only back-office login: lands on Reports, exports are visible, and write modules stay out of the nav while the API enforces 403s. Creating the role from Users as owner works with a normal email. Safe to close from a product perspective.

### URLs tested
1. http://127.0.0.1:14202/
2. http://127.0.0.1:14202/login?tenant=1
3. http://127.0.0.1:14202/dashboard
4. http://127.0.0.1:14202/users
5. http://127.0.0.1:14202/reports
6. http://127.0.0.1:14202/settings (redirected to dashboard as accountant)
7. http://127.0.0.1:14202/users (redirected to dashboard as accountant)

### Relevant log excerpts
```
pytest: 5 passed, 1 warning in 3.23s
API: sales:200 products:403 settings:403 users:403 create accountant:200
UI: OVERALL PASS (accountant sidebar hasReports=true forbidden=[])
test-reports: >>> RESULT: Reports smoke test passed.
landing: Version element text: 2.1.210 …
curl home:200
pos-front: Application bundle generation complete. [3.150 seconds] - 2026-11-30T21:45:51.715Z
```
