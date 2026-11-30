# Restrict unmark-paid for waiters (#471)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/471
- **471**

## Status
- **UNTESTED** - implementation done; ready for tester
- **Started:** 2026-11-30T16:38:00Z
- **Implemented:** 2026-11-30T16:40:42Z

## Problem / goal
Waiters with `order:mark_paid` can also call `PUT /orders/{id}/unmark-paid`. Cash control needs default restriction so only owner/admin can clear paid, with a Settings toggle for venues that want the old behaviour.

## High-level instructions for coder
- Tenant setting (default strict): only owner/admin may unmark-paid; optional Settings toggle restores waiter unmark.
- API 403 when restricted; UI hides Unmark paid for roles without access.
- Pytest + docs note in 0008 or 0071.
- Work on **`development`**.


## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_unmark_paid_managers_only.py -q`
2. As waiter: mark an order paid, confirm **Unmark paid** is hidden; direct `PUT /orders/{id}/unmark-paid` returns 403.
3. As owner/admin: Unmark paid still works.
4. Settings → Payments: turn off **Only owner/admin may unmark paid**, save; as waiter, Unmark paid appears and works.
5. Turn the setting back on (default strict).


## Follow-up (Access rights panel)
- Settings → **Access rights** configures \`unmark_paid_roles\` (owner/admin/waiter checkboxes).
- Paid-order soft-delete toggle also lives on that panel (#472).
