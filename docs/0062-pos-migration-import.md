# Import / migration from an existing POS (CSV cutover)

**Status:** Products + categories (#321 / #336); **tables + billing customers** (#467); **historical orders** (#589).  
**Related:** umbrella [#52](https://github.com/satisfecho/pos/issues/52), `docs/0050-github-issue-52-split-plan.md` Issue 5, `docs/0032-github-issues-roadmap.md`, [#336](https://github.com/satisfecho/pos/issues/336), [#467](https://github.com/satisfecho/pos/issues/467), [#589](https://github.com/satisfecho/pos/issues/589).

## Approach (how others ingest menus → Satisfecho)

Common POS / menu tools usually pick one of:

| Approach | Pros | Cons |
|----------|------|------|
| **Strict CSV column map** | Predictable, auditable, easy to test | Vendor exports need renaming |
| **AI / fuzzy column mapping** | Handles messy headers | Needs API key; must still preview before write |
| **Vision from photos/PDFs** | Works when there is no spreadsheet | OCR/layout errors; privacy notice |

**Satisfecho recommendation:** one pipeline - **parse → preview → explicit confirm**. Staff **Products → bulk import** accepts **JSON**, **CSV/TSV** (aliases + optional AI header map), and **menu-photo vision**. Tables and Factura customers use the same preview/confirm pattern (CLI + staff **Import CSV**). Never auto-write without confirm. Excel `.xlsx` stays out of scope (export CSV first).

## What it does

Restaurants switching from another system can load:

1. **Menu catalog** - product name, price, category, optional fields (#321).
2. **Tables** - name, seats, floor (creates floor if missing) (#467).
3. **Billing customers (Factura)** - name plus email and/or tax id, optional company/address/phone (#467).
4. **Historical orders** - past paid tickets with line items; optional table/customer (#589).

## Column map (CSV ↔ `Product`)

| CSV column | Required | Maps to | Notes |
|------------|----------|---------|--------|
| `name` | yes | `Product.name` | Match key for idempotent update (case-insensitive, trimmed). |
| `price` | one of price / price_cents | `price_cents` | Major units (e.g. `12.50`); comma decimal accepted. |
| `price_cents` | one of price / price_cents | `Product.price_cents` | Integer cents; must be &gt; 0. |
| `cost` | no | `cost_cents` | Major units. |
| `cost_cents` | no | `Product.cost_cents` | Integer ≥ 0. |
| `category` | no | `Product.category` | Normalized to canonical English keys (e.g. Entrantes → Starters). |
| `subcategory` | no | `Product.subcategory` | Free text. |
| `description` | no | `Product.description` | |
| `ingredients` | no | `Product.ingredients` | Comma-separated list string. |

**Aliases** (case-insensitive) are accepted in staff UI and CLI parse, e.g. `producto`/`product`/`item` → `name`, `precio`/`preis`/`prix` → `price`, `categoria`/`kategorie` → `category`. See `CSV_HEADER_ALIASES` in `back/app/product_bulk_import.py`.

Unknown columns cause a hard parse error unless **AI column mapping** is enabled in the staff CSV tab (`use_ai_mapping`, requires `PRODUCT_VISION_*`). AI may map leftover headers to canonical fields or drop non-product columns (SKU, stock); unmapped leftovers still error. Header names are case-insensitive. UTF-8 with optional BOM (Excel) is supported; **TSV** (tab) and `;`-delimited files are sniffable. Max **500** data rows per file.

Sample file: `back/fixtures/migration/sample_products.csv`.

## Staff UI vs CLI

| Path | Formats | Writes |
|------|---------|--------|
| **Products → bulk import** | JSON paste/file; CSV/TSV paste/file (+ optional AI header map); menu photo (vision) | Only after preview **confirm** via `POST /products/bulk-import/confirm` |
| **CLI** `python -m app.seeds.import_products_csv` | CSV file path | `--dry-run` (no write) or `--apply` (refuses if any row invalid) |

API: `POST /products/bulk-import/preview-csv` with `{ "csv": "...", "use_ai_mapping": false }`. On a blocking cell parse failure the response is **400** with detail `csv_cell_error:row=<line>:column=<header>:reason=<code>` (spreadsheet line includes the header as row 1) so staff can fix the cell without a generic import error.

## Pre-cutover checklist

1. Confirm the **target tenant id** (never import without `--tenant-id`).
2. Export the old POS menu to CSV; rename columns to the map above (or rely on aliases / staff AI mapping).
3. Copy the file into the backend container tree (e.g. `back/fixtures/migration/your_menu.csv` → `/app/fixtures/migration/your_menu.csv`).
4. Prefer a maintenance window; take a DB backup / snapshot if the tenant already has live orders.
5. Run **dry-run** until `invalid=0`.

## Dry-run

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back \
  python -m app.seeds.import_products_csv \
  --tenant-id 1 \
  --csv /app/fixtures/migration/sample_products.csv \
  --dry-run
```

Prints a per-row report (`create` / `update` / `INVALID`) and **writes nothing**. Invalid soft-validation rows name the **spreadsheet line** (header = 1) and **column** (e.g. `column=price:price_must_be_positive`). Hard parse failures (non-numeric cell, etc.) raise `csv_cell_error:row=…:column=…:reason=…` before any preview. Exit code `1` if any row is invalid; `2` on parse/IO errors.

## Apply

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back \
  python -m app.seeds.import_products_csv \
  --tenant-id 1 \
  --csv /app/fixtures/migration/sample_products.csv \
  --apply
```

- Refuses to write if **any** row is invalid (fix the CSV first).
- Creates new products; **updates** existing products with the same name for that tenant.
- Does not delete products missing from the CSV.

## Rollback

- There is no automatic undo. Prefer dry-run + backup before apply.
- To remove mistaken imports: delete or edit products in the staff **Products** UI, or restore the DB backup.
- Re-running `--apply` with corrected prices/categories is safe for matching names.

## Smoke tests after apply

1. Staff app → **Products**: new/updated names and categories visible.
2. Public menu / delivery menu for the tenant shows the imported dishes (if those channels are enabled).
3. Optional API: `GET /products` as a tenant owner.
4. Backend unit tests: `python3 -m pytest tests/test_import_products_csv.py tests/test_product_bulk_import.py -q` inside the `back` container.

## Alternative: staff UI (JSON / CSV)

Operators can use **Products → bulk import** with JSON or CSV/TSV through the same preview + confirm flow (no CLI required). Same validation and idempotency.

## Tables CSV (#467)

| CSV column | Required | Maps to | Notes |
|------------|----------|---------|--------|
| `name` | yes | `Table.name` | Match key (case-insensitive, trimmed). |
| `seats` / `seat_count` | no | `Table.seat_count` | Default **4**; must be 1-99. |
| `floor` / `floor_name` | no | `Floor.name` | Creates floor if missing for the tenant. |

Sample: `back/fixtures/migration/sample_tables.csv`.

```bash
docker compose exec back python -m app.seeds.import_tables_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_tables.csv --dry-run

docker compose exec back python -m app.seeds.import_tables_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_tables.csv --apply
```

Staff: **Tables → Import CSV** (preview → confirm). API: `POST /tables/bulk-import/preview-csv`, `POST /tables/bulk-import/confirm`.

## Billing customers CSV (#467)

| CSV column | Required | Maps to | Notes |
|------------|----------|---------|--------|
| `name` | yes | `BillingCustomer.name` | Contact / display name. |
| `email` | one of email / tax_id | `email` | Match key (see setting below). |
| `tax_id` | one of email / tax_id | `tax_id` | CIF / NIF / VAT. |
| `company_name` | no | `company_name` | |
| `address` | no | `address` | |
| `phone` | no | `phone` | |
| `birth_date` | no | `birth_date` | `YYYY-MM-DD` or `DD/MM/YYYY`. |

**Match precedence** (tenant setting `billing_customer_import_match`, Settings → Taxes):

| Value | Behaviour |
|-------|-----------|
| `email_then_tax_id` (default) | Match existing by email first, else tax id. |
| `tax_id_then_email` | Match by tax id first, else email. |

Rows need at least one of email or tax id. Sample: `back/fixtures/migration/sample_billing_customers.csv`.

```bash
docker compose exec back python -m app.seeds.import_billing_customers_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_billing_customers.csv --dry-run

docker compose exec back python -m app.seeds.import_billing_customers_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_billing_customers.csv --apply
```

Staff: **Customers → Import CSV**. API: `POST /billing-customers/bulk-import/preview-csv`, `POST /billing-customers/bulk-import/confirm`.

Tests: `python3 -m pytest tests/test_import_tables_csv.py tests/test_import_billing_customers_csv.py -q` inside `back`.

## Historical orders CSV (#589)

One **CSV row per line item**. Rows that share the same ``external_ref`` become one order.

| CSV column | Required | Maps to | Notes |
|------------|----------|---------|--------|
| `external_ref` | yes | idempotency key | Stored as `Order.external_order_ref` = `migration:{ref}`. Re-import skips. |
| `ordered_at` | yes | `created_at` / `paid_at` | ISO-8601 or `DD/MM/YYYY` (optional time). |
| `product_name` | yes | `OrderItem.product_name` | Must match an existing tenant product (case-insensitive). |
| `quantity` | yes | `OrderItem.quantity` | 1-999. |
| `unit_price` / `unit_price_cents` | no* | `OrderItem.price_cents` | Major units or cents. If omitted, uses catalog product price. |
| `table` | no | `Order.table_id` | Match by table name; error if unknown. |
| `customer_name` | no | `Order.customer_name` | |
| `billing_customer_email` / `billing_customer_tax_id` | no | `billing_customer_id` | Must match an existing Factura customer when set. |
| `payment_method` | no | `payment_method` | Default **`import`**. |
| `notes` / `line_notes` | no | order / item notes | Order notes get an `[imported historical order]` prefix. |
| `total` / `total_cents` | no | soft check | Soft-invalid if differs from sum of lines by more than 1 cent. |

**Aliases** (case-insensitive): `order_ref`/`pedido` → `external_ref`, `date`/`fecha` → `ordered_at`, `producto`/`item` → `product_name`, `qty`/`cantidad` → `quantity`, `precio`/`preis` → `unit_price`, `mesa` → `table`.

**Behaviour:**

- Creates **`paid`** orders with **`delivered`** items only.
- Does **not** allocate live fiscal invoice numbers (no VeriFactu / TSE rows).
- Does **not** set `table.active_order_id` (no open-table cutover).
- Products must already exist (import menu first via products CSV).
- Max **2000** line rows / **500** logical orders per file.

Sample: `back/fixtures/migration/sample_orders.csv`.

```bash
docker compose exec back python -m app.seeds.import_orders_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_orders.csv --dry-run

docker compose exec back python -m app.seeds.import_orders_csv \
  --tenant-id 1 --csv /app/fixtures/migration/sample_orders.csv --apply
```

Staff: **Orders → Import CSV** (owner/admin with `order:delete`). API: `POST /orders/bulk-import/preview-csv`, `POST /orders/bulk-import/confirm`.

Tests: `python3 -m pytest tests/test_import_orders_csv.py -q` inside `back`.

## Non-goals

- Multi-file / multi-tenant batch in one command
- Full Excel / `.xlsx` parser (export CSV first)
- Images / SKU barcodes / stock quantities as first-class product import columns (SKU may be dropped only via explicit/AI map)
- Provider catalog import
- Separate floors-only CSV (floor column on tables CSV is enough for MVP)
- Allocating live fiscal numbers for imported history (human/product decision if ever needed)
