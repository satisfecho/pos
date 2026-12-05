# Staff home mode (#510)

## Goal

Let table-service restaurants opt into a **table-first** staff landing: after login (and when tapping the POS brand), staff with table access open the floor plan (`/tables/canvas`) instead of the generic dashboard. Non-table workflows keep the current dashboard home by default.

## Setting

| Field | Values | Default |
|-------|--------|---------|
| `tenant.staff_home_mode` | `dashboard` \| `tables_canvas` | `dashboard` |

Configure under **Settings → Navigation**.

- **dashboard:** login and POS brand go to `/dashboard` (unchanged).
- **tables_canvas:** login and POS brand go to `/tables/canvas` when the **Tables** UI module is enabled and the role can open `/tables` (owner, admin, waiter, receptionist). Otherwise fall back to `/dashboard`.
- **Accountant** role still lands on `/reports`.
- Sidebar **Home** (`NAV.HOME`) always stays `/dashboard` so onboarding checklist and dashboard cards remain one click away.

Exposed on `GET/PUT /tenant/settings`.

## Tests

- Backend: `back/tests/test_staff_home_mode.py`
- Smoke: `npm run test:staff-home-mode --prefix front`
