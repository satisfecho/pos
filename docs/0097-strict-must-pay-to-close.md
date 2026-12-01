# Strict must-pay-to-close (#465)

Optional tenant setting that blocks staff from closing a table, soft-deleting an order, or marking an unpaid order **completed** when the ticket still has billable items and is unpaid.

## Defaults

| Setting | Default |
|---------|---------|
| `strict_must_pay_to_close` (master) | **false** (current dismissible behaviour) |
| `strict_must_pay_dine_in` | **true** (used when master is on) |
| `strict_must_pay_takeaway` | **true** |
| `strict_must_pay_delivery` | **false** |
| `strict_must_pay_allow_override` | **true** (owner/admin password once) |

Channel buckets:

- **dine-in** - `order_channel=table` on a normal floor table
- **takeaway** - table named take-away / home ordering (same helpers as menu PIN skip)
- **delivery** - `satisfecho_delivery` or `marketplace`

Empty orders (no active lines) can still be cleaned up on table close.

## API

- Settings via `GET/PUT /tenant/settings` (booleans above).
- `GET /tenant/order-payment-policy` also returns the flags plus `can_strict_must_pay_override`.
- Blocked actions return **409** with `detail: { "code": "strict_must_pay_required", "message": "..." }`.
- Optional body `{ "override_password": "..." }` on:
  - `POST /tables/{id}/close`
  - `DELETE /orders/{id}`
  - `PUT /orders/{id}/status` (field on status body when moving to `completed`)
- Successful override writes an `order_change_event` with action `strict_must_pay_override`.

## UI

- Settings → Payments: master toggle + channel toggles + override toggle.
- Tables: on 409, owner/admin get a password modal; others see a clear error.
- Orders: delete shows a must-pay message when blocked.

## Related

- Guest-side **Immediate payment required** (`immediate_payment_required`) is separate. When on, the menu pay sheet opens after place and hides **Pay later**. When off (default), guests can choose **Pay later** to keep the unpaid table bill. Orders are still created unpaid first; this flag does not block place-order on the API.
- Soft-delete of **paid** orders still follows `delete_paid_orders_owner_only` (#472).
