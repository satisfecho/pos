# Staff home mode (#510, #523)

## Goal

Let table-service restaurants opt into a **table-first** staff landing: after login (and when tapping the POS brand), staff with table access open either the floor plan setup canvas (`/tables/canvas`) or the **Waiter floor** (`/waiter`) instead of the generic dashboard. Non-table workflows keep the current dashboard home by default.

## Setting

| Field | Values | Default |
|-------|--------|---------|
| `tenant.staff_home_mode` | `dashboard` \| `tables_canvas` \| `waiter_floor` | `dashboard` |

Configure under **Settings → Navigation**.

- **dashboard:** login and POS brand go to `/dashboard` (unchanged).
- **tables_canvas:** login and POS brand go to `/tables/canvas` for owners/admins when the **Tables** UI module is enabled and the role can open `/tables`. **Waiter** and **receptionist** roles land on `/waiter` instead (sensible service home, #523). Otherwise fall back to `/dashboard`.
- **waiter_floor:** login and POS brand go to `/waiter` for any table-capable role (owner, admin, waiter, receptionist) when Tables is enabled. Otherwise fall back to `/dashboard`.
- **Accountant** role still lands on `/reports`.
- Sidebar **Home** (`NAV.HOME`) always stays `/dashboard` so onboarding checklist and dashboard cards remain one click away.

Exposed on `GET/PUT /tenant/settings`.

## Tests

- Backend: `back/tests/test_staff_home_mode.py`
- Smoke (tables canvas): `npm run test:staff-home-mode --prefix front`
- Smoke (waiter floor home, #523): `npm run test:staff-home-waiter-floor --prefix front`
- Smoke (shared header alignment across Orders / Waiter / Tables canvas, #526): `npm run test:staff-pos-header-alignment --prefix front`
