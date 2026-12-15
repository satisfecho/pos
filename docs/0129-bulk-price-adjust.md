# Bulk price adjust (staff Products)

Staff can raise or lower **all** tenant product prices in one flow from `/products`.

## UI

Toolbar button **Update prices** opens a modal:

1. Enter a **percent** change (e.g. `10` = +10%, `-5` = -5%).
2. Choose **rounding** (default nearest **ten cents**, e.g. 2.70 / 3.10).
3. Optional: limit to the **current list filter**.
4. **Preview** the old vs new prices.
5. **Confirm** to write.

Nothing is saved until confirm.

## Rounding

Applied after the percent math (prices are integer cents):

| Mode | Effect |
|------|--------|
| `step_10` (default) | Nearest ten cents (e.g. 2.70, 3.10, 21.10) |
| `ending_95` | Nearest `x.95` (e.g. 5.01 → 4.95 or 5.95) |
| `ending_99` | Nearest `x.99` |
| `ending_00` | Nearest whole unit |
| `step_50` | Nearest `0.50` |
| `none` | Exact cents (half-up) |

## API

| Method | Path | Role |
|--------|------|------|
| `POST` | `/products/bulk-price-adjust/preview` | `product:write` |
| `POST` | `/products/bulk-price-adjust/confirm` | `product:write` |

Body:

```json
{
  "percent": 10,
  "rounding": "step_10",
  "product_ids": null
}
```

`product_ids` is optional. When set, only those ids for the current tenant are updated.

Scope matches single-product `PUT /products/{id}`: **current tenant only** (not group-shared rows owned by another tenant).

## Code

- `back/app/product_bulk_price.py`
- `back/app/product_bulk_price_routes.py`
- `front/src/app/products/product-bulk-price.component.ts`
- Tests: `back/tests/test_product_bulk_price.py`
