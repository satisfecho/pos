# Tenant activity audit (owners + devops)

Domain audit for **security and floor ops** - not every database write. Complements the order cash-control log ([0096-order-change-audit.md](0096-order-change-audit.md)).

## Owner view

**Settings** -> **Security** -> **Login & security activity** (owner/admin only). Own date range and optional category filter (not on Sales & revenue Reports; see #543):

| Category | Actions |
|----------|---------|
| Logins | `login_ok`, `login_fail` |
| Staff | `user_create`, `user_delete`, `user_role_change` |
| Tables | `table_join`, `table_unjoin` |
| Cash settings | `cash_settings_change` (must-pay, unmark roles, fiscal mode, staff OTP enforce, ...) |

Emails in summaries use a short hint (`w***r@domain`), not full secrets. Failed logins need a known user or `tenant_id` on `/token` so the event can attach to a restaurant.

## API

| Method | Path | Notes |
|--------|------|--------|
| GET | `/tenant/activity-events?from_date=&to_date=&category=&action=` | Owner/admin |
| POST | `/client-errors` | Authenticated staff; devops log only (not owner UI) |

## Devops

- Every API response sets **`X-Request-ID`** (echoes inbound header or generates one).
- Access logger `pos.access`: `request_id`, method, path, status, duration, tenant, user.
- Client logger `pos.client`: Angular `ErrorHandler` posts crashes to `/client-errors`.

## Migration

`back/migrations/20261201180000_tenant_activity_event.sql` -> table `tenant_activity_event`.

## Tests

`back/tests/test_tenant_activity_audit.py`
