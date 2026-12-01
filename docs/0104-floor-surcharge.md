# Floor / terrace surcharge (#482)

Optional percentage surcharge configured **per floor** (e.g. terrace / terrasse). Default is **off** (`0%`).

## Config

| Field | Where | Meaning |
|-------|--------|---------|
| `floor.surcharge_percent` | `GET/POST/PUT /floors` | Integer **0-100**. `0` = off. |

Staff set it on **Tables** (tiles view), next to reservation seating zone, when they can manage floors.

## Payable total

Server-authoritative path: `order_payment_service.order_due_cents`.

1. Line items (+ delivery fee on Satisfecho Delivery).
2. Minus loyalty / order-level discount → **base**.
3. **Floor surcharge** = `base * surcharge_percent // 100` when the order's table is on a floor with percent > 0.
4. Plus tip (when included).

Delivery / marketplace orders with no table stay at **0** surcharge.

### Snapshot at settlement

While unpaid, surcharge is computed **live** from the current floor percent (changing the floor % updates open tickets).

When the order is marked paid (or otherwise settled), the app snapshots:

- `order.floor_surcharge_cents`
- `order.floor_surcharge_percent`

Paid totals keep that snapshot if the floor percent changes later. Unmark-paid clears the snapshot back to `0` so live percent applies again.

## Surfaces

| Surface | Behaviour |
|---------|-----------|
| Staff Orders list / mark-paid modal | `floor_surcharge_cents` when > 0; included in `total_cents` / `amount_due_cents` |
| Pre-cuenta / Factura print | Extra line when surcharge > 0 |
| Fiscal line items | "Floor surcharge" line at 21% IVA when > 0 |
| Reports (legacy no payment legs) | Snapshotted surcharge cents added to method totals |
| Public table menu payable | Guest checkout uses the same `order_due_cents` path (no tip) |

## Tests

`back/tests/test_floor_surcharge.py` - floor default, live due, delivery no surcharge, PUT validation, mark-paid snapshot / unmark clear.
