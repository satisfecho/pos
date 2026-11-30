# Soft-delete paid orders - stricter policy (#472)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/472
- **472**

## Status
- **UNTESTED** - implementation done; ready for tester
- **Started:** 2026-11-30T16:41:00Z
- **Implemented:** 2026-11-30T16:45:54Z

## Problem / goal
Soft-delete of paid/completed orders removes them from sales reports. Restrict that to owner by default; Settings can allow owner+admin. Confirm UI should warn that the order leaves Reports. Record who deleted (`deleted_by_user_id`).

## High-level instructions for coder
- Tenant setting default owner-only for paid/completed soft-delete; toggle for owner+admin.
- API 403 for admin when restricted; unpaid cleanup still allowed for `order:delete`.
- UI confirm + hide/disable delete for paid/completed when not allowed.
- Pytest + docs note on report integrity.
- Work on **`development`**.


## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_delete_paid_orders_owner_only.py -q`
2. As admin: delete an unpaid order (OK); delete a paid order → 403 / button hidden.
3. As owner: delete paid order works; confirm dialog mentions Reports.
4. Settings → Payments: turn off **Only owner may delete paid/completed orders**; as admin, paid delete works.
5. Confirm `deleted_by_user_id` set on soft-deleted row.
