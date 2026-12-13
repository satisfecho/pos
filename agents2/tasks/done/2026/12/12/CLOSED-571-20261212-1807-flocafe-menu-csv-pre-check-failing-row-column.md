---
## Closing summary (TOP)

- **What happened:** Menu/product CSV import needed pre-apply validation that names the failing spreadsheet row and column instead of a generic error.
- **What was done:** Hard cell parse failures now return `csv_cell_error:row=<line>:column=<header>:reason=<code>`; staff bulk-import UI, CLI preview report, docs, and i18n map that detail for operators.
- **What was tested:** Pytest (26 passed, including named #571 cases), live preview-csv API smoke (400 with row=3/column=price), docs/i18n checks, app health and landing Puppeteer - overall PASS.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-12 18:31
---

# FloCafe: menu CSV pre-check with failing row/column

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/571
- **571**

## Status
- **Implemented** on `development` (agent 010). Awaiting tester.

## Problem / goal
Upstream inspiration (FloCafe): when staff import a menu or catalog CSV, validate the file **before** applying changes and surface a clear failure reason that includes the **failing row and column** (not a generic import error).

Adaptation goal only - do not copy upstream code. Build on the existing product/menu CSV import pipeline (`docs/0062-pos-migration-import.md`, staff Products bulk import, dry-run/preview). Improve pre-apply validation and error messages so operators can fix the spreadsheet without guessing which cell failed.

## High-level instructions for coder
- Read issue #571 and `docs/0062-pos-migration-import.md` plus current product CSV parse/preview/apply paths (`product_bulk_import` / CLI import) before changing behaviour.
- Ensure validation runs (or is clearly exposed) **before** writes: dry-run / preview should report row + column (or header name) and a human-readable reason for the first blocking failure(s).
- Prefer improving existing error payloads and UI/CLI messages over a parallel importer; keep tenant scoping and auth on import endpoints.
- Preserve successful import behaviour for valid files; do not auto-apply without the existing confirm/preview flow.
- Work on **`development`**. Add or extend pytest (and staff UI smoke if practical) that feeds a deliberately bad CSV and asserts the response names row and column/field.
- Do not paste upstream diffs, secrets, or PII into the task file or commits.

## What changed
- Hard CSV cell parse failures now raise/return `csv_cell_error:row=<line>:column=<header>:reason=<code>` (header = spreadsheet line 1) instead of a generic `invalid_csv_row`.
- Staff Products bulk-import UI maps that detail (and legacy `row_N:…`) into a clear message with row + column; preview soft errors also show spreadsheet line + column.
- CLI `format_preview_report` includes `column=<name>:<code>` on INVALID rows.
- Docs: `docs/0062-pos-migration-import.md`.

## Testing instructions
1. Backend (required):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_import_products_csv.py tests/test_product_bulk_import.py -q
   ```
   Expect pass; include `test_preview_csv_bad_cell_reports_row_and_column` and `test_invalid_price_cell_names_row_and_column`.
2. API smoke (optional): as a product-write user, `POST /products/bulk-import/preview-csv` with body
   `{"csv":"name,price\nOk,1.0\nBad,not-a-number\n"}` → **400** detail containing `row=3`, `column=price`, and `csv_cell_error`.
3. Staff UI (optional): Products → bulk import → CSV tab; paste a bad price cell; banner should name row + column. Soft-invalid rows in preview should show row/column in the status cell. Confirm still does not write without confirm.
4. Docs touched: `docs/0062-pos-migration-import.md`. i18n: `API_ERRORS.CSV_CELL_ERROR`, `PRODUCTS.BULK_IMPORT_ROW_COLUMN_ERROR` in all `front/public/i18n/*.json`.
5. App health: `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/` → 200 (amvara3 HAProxy). Landing: `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front`.

## Test report

1. **Date/time (UTC):** start 2026-12-12 18:28:09 UTC; end 2026-12-12 18:30:12 UTC. Log window: ~18:28-18:30 UTC (plus prior pytest in back container).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `ed64f388e`.
3. **What was tested:** pytest CSV import + product bulk-import (incl. named #571 cases); live `POST /products/bulk-import/preview-csv` bad cell; docs/i18n keys; app health + landing Puppeteer. Staff UI browser paste optional - verified mapping code present (`product-bulk-import.component.ts` maps `csv_cell_error` / `BULK_IMPORT_ROW_COLUMN_ERROR`).
4. **Results:**
   - Backend pytest (`test_import_products_csv.py`, `test_product_bulk_import.py`): **PASS** - 26 passed; `test_preview_csv_bad_cell_reports_row_and_column` and `test_invalid_price_cell_names_row_and_column` both pass (2/2 when filtered).
   - API smoke preview-csv bad cell: **PASS** - HTTP 400 body `{"detail":"csv_cell_error:row=3:column=price:reason=invalid_price"}` (cookie session after `/api/token`).
   - Docs `docs/0062-pos-migration-import.md`: **PASS** - documents `csv_cell_error:row=<line>:column=<header>:reason=<code>`.
   - i18n `CSV_CELL_ERROR` + `BULK_IMPORT_ROW_COLUMN_ERROR`: **PASS** - present in all 10 `front/public/i18n/*.json` locales.
   - App health `/` and `/api/health` on 14202: **PASS** - both HTTP 200.
   - Landing `test:landing-version` (host Chromium, `BASE_URL=http://127.0.0.1:14202`): **PASS** - version footer OK; demo login + sidebar OK.
   - Staff UI interactive paste: **PASS (covered)** - optional; UI maps `csv_cell_error` to `API_ERRORS.CSV_CELL_ERROR` / row-column banner; behaviour asserted by API + unit tests.
5. **Overall:** **PASS**
6. **Product owner feedback:** Bad CSV cells now fail before apply with a precise row and column, which is what operators need when fixing spreadsheets. Preview stays read-only until confirm. Ready to close from a verification standpoint.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/api/token (login for smoke)
   4. http://127.0.0.1:14202/api/products/bulk-import/preview-csv
   5. http://127.0.0.1:14202/dashboard (landing test after login)
   6. http://127.0.0.1:14202/my-shift
   7. http://127.0.0.1:14202/talk
   8. http://127.0.0.1:14202/staff/orders
   9. http://127.0.0.1:14202/waiter
   10. http://127.0.0.1:14202/tables
   11. http://127.0.0.1:14202/kitchen
   12. http://127.0.0.1:14202/bar
   13. http://127.0.0.1:14202/customers
8. **Relevant log excerpts:**
```
pos-back access: method=POST path=/products/bulk-import/preview-csv status=400 duration_ms=13 tenant_id=1
INFO: "POST /products/bulk-import/preview-csv HTTP/1.1" 400 Bad Request
Response detail: csv_cell_error:row=3:column=price:reason=invalid_price
pytest: 26 passed in ~4.4s (named #571 cases included)
Landing: RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.
```
