# Reports-only staff role (view reports, no order edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/474
- **474**

## Status
- **UNTESTED** - implementation done; ready for tester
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
