---
## Closing summary (TOP)

- **What happened:** Order change audit log for mark-paid, unmark-paid, soft-delete, and related staff visibility was implemented and verified.
- **What was done:** Append-only tenant-scoped change events with owner/admin per-order audit UI and Reports date-range list; waiters correctly denied.
- **What was tested:** Pytest (3 passed), owner mark/unmark/soft-delete events, UI audit modal + Reports filter, waiter 403, landing smoke - all PASS.
- **Why closed:** All criteria passed.
- **Closed at (UTC):** 2026-11-30 17:47
---

# Order change audit log (pay, unmark, delete, edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/473
- **473**

## Status
- **CLOSED** - verification PASS
- **Testing started:** 2026-11-30T17:37:36Z
- **Testing finished:** 2026-11-30T17:45:30Z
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


## Test report

1. **Date/time (UTC):** 2026-11-30T17:37:36Z start - 2026-11-30T17:45:30Z end. Log window: `docker logs --since 2026-11-30T17:37:00Z`.
2. **Environment:** Host stack via HAProxy `127.0.0.1:14202` (compose services `pos-back`, `pos-front`, `pos-haproxy`). Branch `development`. `BASE_URL=http://127.0.0.1:14202` (port 4202 not published on this host; 14202 is the live edge).
3. **What was tested:** Pytest `tests/test_order_change_audit.py`; owner mark-paid / unmark-paid / soft-delete + change-events; Reports order-change audit date range + `order_id` filter; waiter 403 on change-events; staff UI Orders audit modal + Reports section; landing smoke.
4. **Results:**
   - Pytest `test_order_change_audit.py`: **PASS** - 3 passed in 2.25s.
   - Owner mark-paid / unmark-paid / soft-delete write events (order 254): **PASS** - actions `mark_paid`, `unmark_paid`, `soft_delete` with actor Fiscal Tester (user 88).
   - Staff UI Orders audit (`/staff/orders` modal on order 253): **PASS** - modal showed "Mark paid (Fiscal Tester)"; API `GET /orders/253/change-events` 200 count=1.
   - Reports → Order change audit date range: **PASS** - UI loaded `[data-testid=reports-order-audit]`; browser saw `GET /orders/change-events?...` 200 count=4 including mark_paid/soft_delete/unmark_paid.
   - Optional order id filter: **PASS** - `GET /orders/change-events?from_date=2026-11-30&to_date=2026-11-30&order_id=254` returned count=3 with the three actions.
   - Waiter `GET /orders/{id}/change-events` 403: **PASS** - waiter token got 403 `Required role: owner, admin` (same for range list).
   - Landing smoke `test:landing-version`: **PASS** - version `2.1.209` and demo restaurant card OK.
   - Contrast check: **N/A** - no colour/branding chrome changes in this task.
5. **Overall:** **PASS**
6. **Product owner feedback:** Managers can see who marked, unmarked, or soft-deleted an order from both the per-order audit modal and the Reports date-range list, and waiters are correctly blocked. The trail is clear enough for cash-control review without exposing extra PII.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/reports
   4. http://127.0.0.1:14202/staff/orders
   5. http://127.0.0.1:14202/ (landing smoke)
8. **Relevant log excerpts (last section):**
```
INFO: PUT /orders/254/mark-paid HTTP/1.1" 200 OK
INFO: GET /orders/254/change-events HTTP/1.1" 200 OK
INFO: PUT /orders/254/unmark-paid HTTP/1.1" 200 OK
INFO: GET /orders/254/change-events HTTP/1.1" 403 Forbidden   # waiter
INFO: GET /orders/change-events?from_date=2026-11-30&to_date=2026-11-30&order_id=254 HTTP/1.1" 200 OK
INFO: GET /orders/253/change-events HTTP/1.1" 200 OK
pytest: 3 passed, 2 warnings in 2.25s
landing: RESULT: Landing page shows version and demo restaurant card.
```
