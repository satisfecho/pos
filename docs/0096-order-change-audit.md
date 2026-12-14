# Order change audit log (#473)

Append-only tenant-scoped audit for material order changes. Complements cash-control settings (#471 / #472). For logins, staff roles, table join/unjoin, and cash settings, see [0105-tenant-activity-audit.md](0105-tenant-activity-audit.md).

## What is recorded

| Action | When |
|--------|------|
| `mark_paid` | Staff mark-paid or a payment leg settles the order |
| `unmark_paid` | Successful unmark-paid |
| `soft_delete` | Successful soft-delete |
| `payment_add` | Staff records a payment leg |
| `payment_void` | Staff voids a payment leg |
| `item_cancel` | Staff cancels an item |
| `item_remove` | Staff removes an item (or qty 0) |
| `item_edit` | Significant edit after kitchen start (preparing/ready) |
| `item_replace` | Staff replaces product on an unpaid undelivered line (#586) |
| `combine_orders` | Staff combined several unpaid table orders into one for payment |

Each row stores: `tenant_id`, `order_id`, `actor_user_id`, `action`, short `summary`, optional JSON `payload` (no secrets / minimal PII), `created_at`.

## API (owner / admin only)

| Method | Path | Notes |
|--------|------|--------|
| GET | `/orders/{id}/change-events` | One order (includes soft-deleted) |
| GET | `/orders/change-events?from_date=&to_date=&order_id=` | Date filter; optional order id |

Waiters and accountants get **403**.

## UI

- **Orders:** Audit button on order cards (owner/admin) opens a modal list.
- **Reports:** Order change audit section uses the same date range; optional order id filter.

## Migration

`back/migrations/20261130172700_order_change_event.sql` creates `order_change_event`.

## Tests

`back/tests/test_order_change_audit.py` - mark/unmark/delete write events; item cancel; owner read OK; waiter forbidden.
