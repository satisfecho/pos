---
## Closing summary (TOP)

- **What happened:** Sales reports needed cash vs card (and other payment-method) totals for end-of-day control, including split-bill legs.
- **What was done:** Extended `GET /reports/sales` with `by_payment_method` (and daily/category/table cuts), CSV/Excel payment-method sheets, docs, and pytest; UI Reports section shows methods from payment legs.
- **What was tested:** Pytest PASS; API/CSV/XLSX PASS; UI By payment method PASS via Puppeteer; smoke home 200.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-11-30 21:31
---

# Reports: daily cash vs card totals (#470)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/470
- **470**

## Status
- **CLOSED** - test PASS 2026-11-30T21:30:12Z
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

## Test report

- **Date/time (UTC):** 2026-11-30T21:25:17Z start – 2026-11-30T21:30:12Z end
- **Log window:** ~2026-11-30T21:25Z–21:30Z (`pos-back`, `pos-front`)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `c2d5f0955`
- **What was tested:** Pytest payment-method attribution; `GET /reports/sales` `by_payment_method*`; CSV `report=payment_method` + XLSX sheets; UI `/reports` By payment method section (owner session via Docker Puppeteer). Contrast N/A (no colour/chrome change in this task).

### Results
1. **Pytest `tests/test_reports_payment_method.py`:** **PASS** – `1 passed` in 1.68s (split legs attributed; not order-level `split`).
2. **API `by_payment_method` (tenant 1, 2026-06-03..2026-11-30):** **PASS** – 5 methods: `stripe`, `cash`, `terminal`, `card`, `unknown` (not a single misleading `split`); daily=39, category=9, table=26.
3. **UI By payment method:** **PASS** – `[data-testid="reports-by-payment-method"]` present; methods `card`, `Cash`; copy notes split bills use each leg; daily/category/table blocks visible.
4. **CSV export `report=payment_method`:** **PASS** – HTTP 200; header `Payment method,Amount (cents),Tips (cents),Orders` with cash/card/terminal/stripe rows.
5. **Excel export:** **PASS** – HTTP 200 (13040 bytes); sheets include `By payment method`, `Payment method daily`, `Payment method by category`, `Payment method by table`.
6. **Optional host `npm run test:reports`:** **SKIP** – host snap Chromium cannot create process singleton (`Failed to create socket directory`). Equivalent UI check run via `ghcr.io/puppeteer/puppeteer:24.2.0` (PASS).
7. **Smoke home:** **PASS** – `http://127.0.0.1:14202/` → 200.

### Overall: **PASS**

### Product owner feedback
Cash vs card (and other methods) now show clearly on Reports for end-of-day control, including daily and optional category/table cuts. Split-bill handling is covered by pytest and UI copy; exports include dedicated payment-method sheets. Unrelated front TS errors from in-progress #482 (terrasse surcharge) appeared in `pos-front` logs and do not belong to this task.

### URLs tested
1. http://127.0.0.1:14202/login
2. http://127.0.0.1:14202/dashboard
3. http://127.0.0.1:14202/reports
4. http://127.0.0.1:14202/api/reports/sales?from_date=2026-06-03&to_date=2026-11-30
5. http://127.0.0.1:14202/api/reports/export?from_date=2026-06-03&to_date=2026-11-30&format=csv&report=payment_method
6. http://127.0.0.1:14202/api/reports/export?from_date=2026-06-03&to_date=2026-11-30&format=xlsx
7. http://127.0.0.1:14202/

### Relevant log excerpts
```
pos-back: GET /reports/sales?from_date=2026-06-03&to_date=2026-11-30 HTTP/1.1" 200 OK
pos-back: GET /reports/export?...format=csv&report=payment_method HTTP/1.1" 200 OK
pos-back: GET /reports/export?...format=xlsx HTTP/1.1" 200 OK
pos-back: GET /reports/sales?from_date=2026-10-31&to_date=2026-11-30 HTTP/1.1" 200 OK
pytest: 1 passed, 1 warning in 1.68s
UI: By payment method present; methods card, Cash; hasDaily true
```
