# Reports: daily cash vs card totals (#470)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/470
- **470**

## Status
- **UNTESTED** - implementation done; ready for tester
- **Started:** 2026-11-30T16:32:00Z
- **Implemented:** 2026-11-30T16:36:09Z

## Problem / goal
Sales reports need totals by `payment_method` (cash vs card and other methods) for end-of-day cash control, with optional category and table breakdown. Split-bill orders must use payment legs, not a single misleading `split` order-level method.

## High-level instructions for coder
- Extend `GET /reports/sales` with `by_payment_method`, daily series by method, and optional `by_payment_method_and_category` / `by_payment_method_and_table`.
- Prefer non-voided `order_payment` legs; fall back to `Order.payment_method` + item revenue when no legs.
- CSV/Excel export sheets for payment methods.
- Update `docs/0016-reports.md`; add pytest coverage.
- Work on **`development`**.

## Implementation notes
- Attribute amounts from payment legs for split bills (#0071).


## Testing instructions
1. Migration/API: with stack up, `docker compose exec back python3 -m pytest tests/test_reports_payment_method.py -q`
2. Open `/reports` as owner/admin/accountant; set date range that includes paid orders with cash and card (or split legs).
3. Assert **By payment method** section shows methods (not a single misleading split total for multi-leg orders).
4. Export Excel and confirm payment-method sheets; optional CSV `report=payment_method`.
5. Optional Puppeteer: `cd front && BASE_URL=http://127.0.0.1:4202 npm run test:reports` (if credentials available).
