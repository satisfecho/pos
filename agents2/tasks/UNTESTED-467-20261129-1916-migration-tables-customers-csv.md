# Migration wizard tables and customers CSV (#467)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/467
- **467**

## Status
- **UNTESTED** - implementation complete on `development`; awaiting tester (011)
- **Human decisions posted:** 2026-11-29 on #467 (Decision comment). Prefer **tenant Settings** whenever a behavior can vary by restaurant.

## Problem / goal
Migration wizard tables and customers CSV. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## What was implemented
- Backend: `tables_csv_import` / `billing_customers_csv_import` (parse → preview → confirm); CLI `import_tables_csv`, `import_billing_customers_csv`; API under `/tables/bulk-import` and `/billing-customers/bulk-import`.
- Tenant column + setting `billing_customer_import_match` default `email_then_tax_id` (Settings → Taxes).
- Staff UI: Tables / Customers → **Import CSV**; shared `MigrationCsvImportComponent`.
- Fixtures, pytest (13 passed), `docs/0062`, CHANGELOG.

## Testing instructions

1. **Migrate:** `docker compose exec back python -m app.migrate --check` (schema ≥ `20261130193000`).
2. **Pytest:** `docker compose exec back python3 -m pytest tests/test_import_tables_csv.py tests/test_import_billing_customers_csv.py -q` (expect pass).
3. **CLI dry-run tables:** `docker compose exec back python -m app.seeds.import_tables_csv --tenant-id 1 --csv /app/fixtures/migration/sample_tables.csv --dry-run` → `invalid=0`, no writes.
4. **CLI dry-run customers:** `docker compose exec back python -m app.seeds.import_billing_customers_csv --tenant-id 1 --csv /app/fixtures/migration/sample_billing_customers.csv --dry-run` → `invalid=0`, match_mode `email_then_tax_id`.
5. **Staff UI (optional):** Log in as owner → Tables → Import CSV (preview/confirm); Customers → Import CSV; Settings → Taxes → customer CSV match select visible.
6. **Smoke:** `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front` (or local HAProxy port).
7. **Docs:** Skim `docs/0062-pos-migration-import.md` tables + billing customers sections.
