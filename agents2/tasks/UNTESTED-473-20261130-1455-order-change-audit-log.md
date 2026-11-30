# Order change audit log (pay, unmark, delete, edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/473
- **473**

## Status
- **UNTESTED** - implementation done; ready for tester
- **Started:** 2026-11-30T17:27:35Z
- **Implemented:** 2026-11-30T17:40:00Z

## Problem / goal
Provide a tenant-visible audit trail for material order changes: mark paid / unmark paid, payment legs, soft-delete, item cancel/remove, and significant edits after send-to-kitchen. Managers need to see who changed cash-relevant state; existing partial audit is incomplete for staff review.

## High-level instructions for coder
- Design append-only (or equivalent) audit events scoped by tenant + order.
- Capture at least: actor user id, action, timestamp, and a short before/after or payload summary (no secrets / minimal PII).
- Staff UI for owner/admin: view audit for one order and/or filter by date.
- Soft-delete and unmark-paid must always write an event when those actions succeed.
- Docs + pytest for event creation on the critical paths.
- Complements cash-control permission work (unmark-paid / soft-delete issues); keep scope to audit recording and staff visibility.
- Work on **`development`**.


## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_order_change_audit.py -q`
2. As owner/admin: mark paid → unmark paid → soft-delete; open Orders → Audit on the order (or soft-deleted via API) and confirm events.
3. Reports → Order change audit: date range shows events; optional order id filter.
4. As waiter: `GET /orders/{id}/change-events` returns 403.
5. Landing smoke: `cd front && BASE_URL=http://127.0.0.1:4202 npm run test:landing-version`
