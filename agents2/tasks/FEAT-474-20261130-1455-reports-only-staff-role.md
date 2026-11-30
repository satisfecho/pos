# Reports-only staff role (view reports, no order edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/474
- **474**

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
