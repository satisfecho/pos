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
