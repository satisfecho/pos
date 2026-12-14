# Migration fixtures

Sample CSVs for POS cutover import (#321 products, #467 tables + billing customers, #589 historical orders).

- **`sample_products.csv`** - menu catalog (no real customer PII).
- **`sample_tables.csv`** - tables with seats and floor names.
- **`sample_billing_customers.csv`** - Factura customers (Amvara contact emails only).
- **`sample_orders.csv`** - historical paid orders (line-per-row; demo product names).
- Column maps and runbook: **`docs/0062-pos-migration-import.md`**.
