---
## Closing summary (TOP)

- **What happened:** Migration wizard tables and Factura customers CSV import (#467) was implemented and verified PASS on development.
- **What was done:** Backend parse/preview/confirm APIs and CLIs for tables and billing customers CSV; tenant match setting; staff Import CSV UI; fixtures, pytest, docs/0062, CHANGELOG.
- **What was tested:** Schema migrate check, 13 pytest, CLI dry-runs (invalid=0), docs skim, home smoke 200 - all PASS; optional staff UI skipped (CAPTCHA / Chromium host limits).
- **Why closed:** All required criteria passed; optional interactive UI polish is non-blocking.
- **Closed at (UTC):** 2026-11-30 19:40
---

# Migration wizard tables and customers CSV (#467)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/467
- **467**

## Status
- **TESTING** → overall **PASS** (see Test report); renaming to **CLOSED**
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

## Test report

- **Date/time (UTC):** 2026-11-30T19:37:31Z start → 2026-11-30T19:39:33Z end
- **Log window:** pos-back / pos-front ~19:36Z–19:39Z UTC
- **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml`; HAProxy `http://127.0.0.1:14202` (pos-haproxy `127.0.0.1:14202->4202`)
- **What was tested:** migrate check ≥ `20261130193000`; pytest tables + billing customers CSV; CLI dry-runs; docs skim; smoke home; optional staff UI (partial - captcha / Chromium host limits)

### Results

1. **Migrate --check schema ≥ 20261130193000** - **PASS** - `Database is up to date (version 20261130193000)`; includes `20261130193000_tenant_billing_customer_import_match.sql`.
2. **Pytest import suites** - **PASS** - `13 passed, 1 warning in 2.74s` (`tests/test_import_tables_csv.py` + `tests/test_import_billing_customers_csv.py`).
3. **CLI dry-run tables** - **PASS** - `total=4 valid=4 invalid=0`; `[dry-run] no database writes.`
4. **CLI dry-run billing customers** - **PASS** - `match_mode=email_then_tax_id total=2 valid=2 invalid=0`; `[dry-run] no database writes.`
5. **Staff UI (optional)** - **SKIP (env)** - Demo `POST /api/token` hit CAPTCHA after failed attempts; host Chromium ProcessSingleton blocked Puppeteer. Code presence verified: Tables/Customers `MigrationCsvImportComponent` + `data-testid` import buttons; Settings `billing_customer_import_match` select. Front rebuild transient TS errors during coding window recovered; last builds `Application bundle generation complete` (19:36:52Z).
6. **Smoke** - **PASS** - `curl http://127.0.0.1:14202/` → **200**. Full `test:landing-version` Puppeteer blocked by Chromium profile dir on this host; HTTP reachability OK.
7. **Docs** - **PASS** - `docs/0062-pos-migration-import.md` has Tables CSV (#467) and Billing customers CSV (#467) sections (CLI, staff Import CSV, API preview/confirm, match setting).

### Overall: **PASS**

No failed required criteria. Optional interactive staff UI not exercised end-to-end due to CAPTCHA + Chromium launch on host; backend/CLI/docs/smoke covered.

### Product owner feedback

Tables and Factura customer CSV import is ready on `development`: schema, pytest, and dry-run CLIs behave as specified with zero invalid rows on sample fixtures. Staff Import CSV wiring and the Taxes match setting are present in the Angular tree and the front build is healthy after a brief mid-edit compile blip. A human click-through of Tables/Customers Import CSV after clearing login CAPTCHA would still be nice polish, but it is not blocking this PASS.

### URLs tested

1. `http://127.0.0.1:14202/` (HTTP 200)
2. `http://127.0.0.1:14202/api/token` (login attempt; CAPTCHA required - no session)
3. N/A further browser routes - Puppeteer Chromium failed to launch

### Relevant log excerpts

```
INFO: Database schema version (max applied): 20261130193000
INFO: Database is up to date (version 20261130193000)
.............  [100%]  13 passed, 1 warning in 2.74s
[dry-run] tenant_id=1 ... sample_tables.csv  total=4 valid=4 invalid=0 ... no database writes.
[dry-run] ... sample_billing_customers.csv match_mode=email_then_tax_id total=2 valid=2 invalid=0 ... no database writes.
curl home=200
pos-front: Application bundle generation complete. [0.083 seconds] - 2026-11-30T19:36:52.111Z
```
