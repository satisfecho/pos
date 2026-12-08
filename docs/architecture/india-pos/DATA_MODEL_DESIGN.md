# India POS - Data Model Design

**Status:** Phase 1 design baseline (no migrations written)
**Companion:** `INDIA_GST_ARCHITECTURE.md`, `PAYMENT_ARCHITECTURE.md`, `OFFLINE_ARCHITECTURE.md`, `adr/ADR-0001-tenancy-and-isolation.md`, `adr/ADR-0002-gst-domain-boundary.md`

---

## 1. Principles

1. **Additive only.** No Phase 1 or Phase 2 migration drops a column or table that upstream uses. Deletions require an explicit deprecation milestone and an upstream merge check.
2. **Integer paise everywhere.** All money columns are integer minor units. Existing `*_cents` names are kept; renaming to `*_paise` is cosmetic and rejected because it touches hundreds of call sites for zero behavior gain (ADR-0008).
3. **Snapshot, do not join, for issued documents.** An issued GST document stores its own copies of rates, HSN, GSTIN, and amounts. A later rate change must not alter history.
4. **Tenant scoping stays application-level.** 50 tenant-scoped tables exist: 32 inherit `TenantMixin` and 19 declare an explicit `tenant_id`, with one overlap. Row-level security is evaluated separately in ADR-0001 and is not part of the pilot.
5. **One restaurant per installation.** The `tenant` row remains as the isolation root. Multi-restaurant behavior is not built, but the column is not removed, so upstream merges stay feasible.
6. **Provider data is reference data.** Razorpay identifiers are stored alongside the ledger, never used to compute payable amounts.

---

## 2. Existing model inventory (reused)

| Entity | Table | Key fields relevant to India | Reuse decision |
|--------|-------|------------------------------|----------------|
| `Tenant` | `tenant` | `name`, `address`, `tax_id`, `cif`, `country_code`, `timezone`, `currency_code`, `default_language`, `default_tax_id`, `price_display_mode`, `logo_filename` | EXTEND with GST identity and brand fields |
| `User` | `user` | `tenant_id`, `role`, `email`, `totp` fields | REUSE |
| `Tax` | `tax` | `name`, `rate_percent` (single integer), `valid_from`, `valid_to` | KEEP for legacy and non-India installs; not extended for GST |
| `Product` | `product` | `price_cents`, `tax_id`, `category`, `subcategory`, `kitchen_station_id`, `skip_kitchen`, `course` | EXTEND with GST profile link |
| `ProductQuestion` | `product_question` | customization | REUSE |
| `Order` | `order` | `status`, `order_channel`, `table_id`, `paid_at`, `payment_method`, `tip_amount_cents`, `delivery_fee_cents`, `floor_surcharge_cents`, `deleted_at` | EXTEND with GST place of supply and business date |
| `OrderItem` | `orderitem` | `price_cents`, `quantity`, `tax_id`, `tax_rate_percent`, `tax_amount_cents`, `discount_cents`, `status` | EXTEND with GST component snapshot |
| `OrderPayment` | `order_payment` | `amount_cents`, `payment_method`, `stripe_payment_intent_id`, `paid_at`, `voided_at` | EXTEND with provider fields |
| `OrderPaymentItem` | `order_payment_item` | allocation to `order_item_id` | REUSE |
| `OrderChangeEvent` | `order_change_event` | append-only audit | REUSE |
| `FiscalInvoice` | `fiscal_invoice` | `series`, `doc_number`, `full_number`, `mode`, `status`, hash chain | KEEP for Spain mode; India uses `gst_document` |
| `PrintJob` | `print_job` | `job_type`, `printer_role`, `payload`, `status`, `claimed_by_agent_id` | EXTEND with document reference and reprint reason |
| `PrintAgent` | `print_agent` | agent identity and heartbeat | REUSE |
| `OfflineOrderIdempotency` | `offline_order_idempotency` | unique `(tenant_id, idempotency_key)` | REUSE |
| `BillingCustomer` | `billing_customer` | B2B invoice recipient | EXTEND with GSTIN |
| Inventory tables | `ingredient`, movements | stock | REUSE |
| `TenantActivityEvent` | `tenant_activity_event` | audit | REUSE |

### 2.1 Why not extend `Tax`

`Tax` has exactly one `rate_percent` integer. India needs CGST, SGST, IGST, and cess as separate amounts, plus HSN/SAC classification and place-of-supply logic. Adding four columns to `Tax` would:

- Break every existing consumer that reads `rate_percent` as the whole rate.
- Force `Product.tax_id` to mean two different things depending on country.
- Make the VeriFactu invoice builder, which assumes one rate per line, subtly wrong for India.
- Complicate upstream merges, because `Tax` is used by Spanish fiscal code.

Therefore India gets a dedicated domain and `Product.tax_id` stays untouched for compatibility. The new `product_gst_profile` is optional; when absent, the product is not GST-configured and the billing UI refuses to settle it in India mode.

---

## 3. Target India data model

### 3.1 GST identity and rates

```mermaid
erDiagram
  TENANT ||--o{ GST_REGISTRATION : has
  TENANT ||--o{ GST_RATE : defines
  TENANT ||--o{ GST_SERIES : owns
  GST_REGISTRATION ||--o{ GST_DOCUMENT : issues
  GST_RATE ||--o{ PRODUCT_GST_PROFILE : applies_to
  PRODUCT ||--o| PRODUCT_GST_PROFILE : classified_by
  GST_RATE ||--o{ GST_RATE_COMPONENT : composed_of
  GST_SERIES ||--o{ GST_DOCUMENT : numbers
  GST_DOCUMENT ||--o{ GST_DOCUMENT_LINE : contains
  GST_DOCUMENT ||--o| GST_DOCUMENT : credits
  ORDER ||--o{ GST_DOCUMENT : billed_by
  ORDER_PAYMENT ||--o{ GST_DOCUMENT : leg_scoped
```

#### `gst_registration`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK `tenant.id` | indexed |
| `gstin` | varchar(15) | format validated, state code is first two chars |
| `legal_name` | varchar(255) | as on registration |
| `trade_name` | varchar(255) | nullable |
| `state_code` | varchar(2) | derived from GSTIN, stored for queries |
| `address_line1` | varchar(255) | |
| `address_line2` | varchar(255) | nullable |
| `city` | varchar(120) | |
| `pincode` | varchar(10) | |
| `registration_type` | varchar(32) | `regular`, `composition`, `unregistered` |
| `is_primary` | boolean | exactly one primary per tenant |
| `effective_from` | date | |
| `effective_to` | date | nullable |
| `created_at` | timestamptz | |

Constraints: unique `(tenant_id, gstin)`; partial unique index on `(tenant_id)` where `is_primary` and `effective_to is null`.

#### `gst_rate`

A named rate bundle, for example "GST 5 percent food" or "GST 18 percent services".

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `code` | varchar(32) | unique per tenant, for example `GST5_FOOD` |
| `name` | varchar(128) | display |
| `hsn_sac_code` | varchar(8) | default for products using this rate |
| `supply_type` | varchar(16) | `goods`, `service` |
| `price_basis` | varchar(16) | `inclusive`, `exclusive` |
| `is_nil_rated` | boolean | |
| `is_exempt` | boolean | |
| `reverse_charge` | boolean | |
| `effective_from` | date | |
| `effective_to` | date | nullable |
| `created_at` | timestamptz | |

#### `gst_rate_component`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `gst_rate_id` | bigint FK | |
| `component` | varchar(16) | `cgst`, `sgst`, `igst`, `cess` |
| `rate_bp` | integer | basis points, `10000 bp = 100 percent`; 0.25 percent = 25 bp |
| `is_active` | boolean | |

Constraint: unique `(gst_rate_id, component)`.

The canonical rate unit is integer basis points, not a percentage (ADR-0011). A percentage is derived for display as `rate_bp / 100`. Money remains integer paise; `rate_bp` is the only non-money rate field and it is an integer, never a float.

#### `product_gst_profile`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `product_id` | bigint FK `product.id` | unique per tenant and product |
| `gst_rate_id` | bigint FK `gst_rate.id` | nullable for exempt |
| `hsn_sac_code` | varchar(8) | overrides the rate default |
| `price_basis` | varchar(16) | overrides the rate default |
| `effective_from` | date | |
| `effective_to` | date | nullable |
| `created_at` | timestamptz | |

Constraint: unique `(tenant_id, product_id)`.

### 3.2 GST documents

#### `gst_series`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `doc_type` | varchar(16) | `invoice`, `credit_note` |
| `fy_label` | varchar(9) | for example `2026-2027` |
| `prefix` | varchar(16) | for example `INV` |
| `next_number` | integer | starts at 1 per FY |
| `number_width` | smallint | zero padding, default 4 |
| `is_active` | boolean | |
| `created_at` | timestamptz | |

Constraint: unique `(tenant_id, doc_type, fy_label, prefix)`.

Number allocation uses `UPDATE ... SET next_number = next_number + 1 WHERE id = :id RETURNING next_number` inside the same transaction as document insert. That gives gap-free sequencing without a separate counter table and without a read-modify-write race.

#### `gst_document`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | indexed |
| `doc_type` | varchar(16) | `invoice`, `credit_note` |
| `series_id` | bigint FK `gst_series.id` | |
| `doc_number` | integer | |
| `full_number` | varchar(64) | prefix plus FY plus padded number |
| `order_id` | bigint FK `order.id` | nullable for standalone credit note |
| `order_payment_id` | bigint FK `order_payment.id` | nullable, for leg-scoped invoices |
| `original_document_id` | bigint FK `gst_document.id` | set on credit notes |
| `issued_at` | timestamptz | server clock |
| `business_date` | date | tenant timezone business day |
| `fy_label` | varchar(9) | denormalized for reporting |
| `place_of_supply_state_code` | varchar(2) | |
| `supply_type` | varchar(16) | `intra_state`, `inter_state` |
| `seller_gstin` | varchar(15) | snapshot |
| `seller_legal_name` | varchar(255) | snapshot |
| `seller_state_code` | varchar(2) | snapshot |
| `buyer_name` | varchar(255) | nullable |
| `buyer_gstin` | varchar(15) | nullable, B2B |
| `buyer_state_code` | varchar(2) | nullable |
| `taxable_value_paise` | bigint | |
| `discount_paise` | bigint | total discount included in taxable value computation |
| `cgst_paise` | bigint | |
| `sgst_paise` | bigint | |
| `igst_paise` | bigint | |
| `cess_paise` | bigint | |
| `round_off_paise` | bigint | signed |
| `total_paise` | bigint | payable |
| `currency_code` | varchar(3) | `INR` |
| `status` | varchar(16) | `issued`, `cancelled` only. `printed` and `credited` are derived, never stored (section 3.2.1) |
| `cancelled_at` | timestamptz | nullable |
| `cancelled_reason` | varchar(255) | nullable |
| `reason` | varchar(255) | credit note reason |
| `hash` | varchar(64) | document content hash |
| `prev_hash` | varchar(64) | previous document hash for the tenant |
| `print_count` | integer | |
| `created_by_user_id` | bigint FK `user.id` | |

Constraints: unique `(tenant_id, doc_type, full_number)`; **unique `(series_id, doc_number)`** (this is what makes a duplicate number impossible, including for cancelled documents); index `(tenant_id, business_date)`; index `(tenant_id, fy_label, doc_type)`.

##### 3.2.1 Persisted versus derived document state

| Field | Kind | Rule |
|-------|------|------|
| `status` | persisted | `issued` or `cancelled` |
| `print_count` | persisted counter | Incremented on each print; not a state |
| `is_printed` | derived on read | `print_count > 0` or a `print_job` references the document |
| `credit_state` | derived on read | `none` / `partial` / `full` from the sum of linked credit notes |
| `credited_paise` | derived on read | Sum of `total_paise` of credit notes with `original_document_id = id` |
| `amended` | removed | Never stored. A correction is a credit note plus, if needed, a new document |

A cancelled document keeps its row and its `doc_number`. It is never deleted, because the number is part of the legal sequence.

##### 3.2.2 Numbering integrity

`gst_series.next_number` is the next number to allocate; allocated numbers are `1 .. next_number - 1`. For every series, open or closed, the check asserts `count(*) == next_number - 1`, `min(doc_number) == 1`, `max(doc_number) == next_number - 1`, and `count(DISTINCT doc_number) == count(*)`. The full query and failure semantics are in `INDIA_GST_ARCHITECTURE.md` section 6.4. Counting only `status = 'issued'` is explicitly wrong, because cancelled documents still occupy their numbers.


#### `gst_document_line`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | for scoping and safety |
| `document_id` | bigint FK `gst_document.id` | indexed |
| `order_item_id` | bigint FK `orderitem.id` | nullable for fee and tip lines |
| `line_kind` | varchar(16) | `item`, `fee`, `tip`, `round_off`, `discount` |
| `description` | varchar(255) | snapshot |
| `hsn_sac_code` | varchar(8) | snapshot |
| `quantity` | integer | |
| `unit_price_paise` | bigint | snapshot of the **tax-inclusive payable** unit price (same value as `OrderItem.price_cents`) |
| `gross_paise` | bigint | `quantity × unit_price_paise`, tax-inclusive, before discount |
| `discount_paise` | bigint | allocated discount, tax-inclusive |
| `taxable_value_paise` | bigint | `gross_paise - discount_paise`, tax-exclusive |
| `cgst_rate_bp` | integer | snapshot |
| `sgst_rate_bp` | integer | snapshot |
| `igst_rate_bp` | integer | snapshot |
| `cess_rate_bp` | integer | snapshot |
| `total_rate_bp` | integer | `cgst + sgst + igst + cess` snapshot |
| `cgst_paise` | bigint | |
| `sgst_paise` | bigint | |
| `igst_paise` | bigint | |
| `cess_paise` | bigint | |
| `tax_total_paise` | bigint | `cgst + sgst + igst + cess` |
| `line_total_paise` | bigint | `taxable_value_paise + tax_total_paise`, equals `gross_paise - discount_paise` |

Per line: `gross_paise - discount_paise == taxable_value_paise + tax_total_paise == line_total_paise`. `unit_price_paise` is always tax-inclusive even when `price_basis = exclusive`; the exclusive basis only changes the label the UI derives. Definitions and worked examples are in `INDIA_GST_ARCHITECTURE.md` section 3.3.

No foreign key to `gst_rate`, because rates are snapshotted. The original `gst_rate_id` may be stored as nullable reference for traceability.

### 3.3 Payment model additions

```mermaid
erDiagram
  TENANT ||--o{ PAYMENT_PROVIDER_CONFIG : configures
  TENANT ||--o{ PAYMENT_EVENT : receives
  TENANT ||--o{ PAYMENT_SETTLEMENT : reconciles
  ORDER ||--o{ ORDER_PAYMENT : has
  ORDER_PAYMENT ||--o{ PAYMENT_REFUND : refunded_by
  PAYMENT_SETTLEMENT ||--o{ PAYMENT_SETTLEMENT_LINE : contains
  ORDER_PAYMENT ||--o{ PAYMENT_SETTLEMENT_LINE : matched
  ORDER_PAYMENT ||--o{ GST_DOCUMENT : invoiced_by
```

#### `order_payment` additions

| Column | Type | Notes |
|--------|------|-------|
| `provider` | varchar(32) | nullable: `razorpay`, `stripe`, `revolut`, `manual` |
| `provider_reference` | varchar(128) | provider order or payment id |
| `provider_status` | varchar(32) | `created`, `authorized`, `captured`, `failed`, `refunded` |
| `provider_fee_paise` | bigint | nullable, from settlement |
| `idempotency_key` | varchar(64) | nullable, unique per tenant when present |
| `confirmed_at` | timestamptz | nullable, when provider confirmed |

Existing `stripe_payment_intent_id` stays for backward compatibility. New code writes `provider_reference` and may mirror Stripe into the old column during transition.

#### `payment_provider_config`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `provider` | varchar(32) | |
| `mode` | varchar(16) | `test`, `live` |
| `key_id` | varchar(64) | public identifier, not secret |
| `key_secret_encrypted` | bytea | encrypted with application key |
| `webhook_secret_encrypted` | bytea | encrypted |
| `is_active` | boolean | |
| `created_at`, `updated_at` | timestamptz | |

Constraint: unique `(tenant_id, provider, mode)`.

Encryption uses a key derived from a bootstrap secret stored outside the database. Phase 2 must not ship this table with plaintext secrets.

#### `payment_event`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `provider` | varchar(32) | |
| `provider_event_id` | varchar(128) | |
| `event_type` | varchar(64) | |
| `signature_valid` | boolean | |
| `payload` | jsonb | raw body after validation |
| `received_at` | timestamptz | |
| `processed_at` | timestamptz | nullable |
| `result` | varchar(32) | `applied`, `duplicate`, `ignored`, `failed` |
| `error_message` | varchar(500) | nullable |

Constraint: unique `(tenant_id, provider, provider_event_id)`. That is the replay guard.

#### `payment_refund`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `order_payment_id` | bigint FK | |
| `provider` | varchar(32) | |
| `provider_refund_id` | varchar(128) | nullable until confirmed |
| `amount_paise` | bigint | |
| `status` | varchar(16) | `requested`, `processing`, `completed`, `failed` |
| `reason` | varchar(255) | |
| `created_by_user_id` | bigint FK | |
| `created_at`, `completed_at` | timestamptz | |

#### `payment_settlement` and `payment_settlement_line`

Settlement is a provider payout for a date range. Lines match ledger payments to settlement amounts so variance is explainable.

| `payment_settlement` | Type |
|----------------------|------|
| `id` | bigserial PK |
| `tenant_id` | bigint FK |
| `provider` | varchar(32) |
| `provider_settlement_id` | varchar(128) |
| `settlement_date` | date |
| `gross_paise` | bigint |
| `fee_paise` | bigint |
| `tax_on_fee_paise` | bigint |
| `net_paise` | bigint |
| `status` | varchar(16) |
| `imported_at` | timestamptz |

| `payment_settlement_line` | Type |
|---------------------------|------|
| `id` | bigserial PK |
| `tenant_id` | bigint FK |
| `settlement_id` | bigint FK |
| `order_payment_id` | bigint FK nullable |
| `provider_payment_id` | varchar(128) |
| `amount_paise` | bigint |
| `fee_paise` | bigint |
| `match_status` | varchar(16) `matched`, `unmatched`, `variance` |

### 3.4 Operational entities

#### `day_close`

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `business_date` | date | unique per tenant |
| `opened_at`, `closed_at` | timestamptz | |
| `closed_by_user_id` | bigint FK | |
| `gross_sales_paise` | bigint | |
| `net_sales_paise` | bigint | |
| `tax_paise` | bigint | |
| `cash_expected_paise` | bigint | |
| `cash_counted_paise` | bigint | |
| `variance_paise` | bigint | signed |
| `invoice_count` | integer | |
| `credit_note_count` | integer | |
| `status` | varchar(16) | `open`, `closed`, `reopened` |
| `notes` | text | |

Constraint: unique `(tenant_id, business_date)`.

#### `device_registration`

Supports LAN terminal identity and certificate pinning.

| Column | Type | Notes |
|--------|------|-------|
| `id` | bigserial PK | |
| `tenant_id` | bigint FK | |
| `device_id` | varchar(64) | client-generated stable id |
| `name` | varchar(120) | for example "Counter 1" |
| `role` | varchar(32) | `billing`, `kds`, `display`, `print-agent` |
| `cert_fingerprint` | varchar(128) | nullable |
| `last_seen_at` | timestamptz | |
| `is_active` | boolean | |

Constraint: unique `(tenant_id, device_id)`.

### 3.5 Branding

Branding is **not** a database entity. The decision is:

- Build-time brand config file (name, logo, palette, product URLs) under a single module.
- Runtime tenant overrides continue through existing `Tenant.logo_filename`, `public_primary_color`, `public_background_color`.
- No new brand table, because branding is per-installation, not per-restaurant-tenant in a multi-tenant sense.

ADR-0005 records this.

---

## 4. Field-level compatibility rules

| Existing field | Keep semantics | New behavior |
|----------------|----------------|--------------|
| `Tax.rate_percent` | Single total rate, Spanish mode | Unchanged. India mode does not read it for new orders |
| `Product.tax_id` | Legacy tax reference | Unchanged. India mode reads `product_gst_profile` |
| `OrderItem.tax_rate_percent` | Single rate snapshot | India mode also writes component snapshot columns on the same row (additive) |
| `OrderItem.tax_amount_cents` | Total tax for the line | India mode keeps total tax here, components in new columns |
| `Order.payment_method` | Settlement summary | Unchanged. Provider detail lives on `order_payment` |
| `FiscalInvoice` | Spain VeriFactu | Unchanged. India uses `gst_document` |

### 4.1 Additive columns on `OrderItem`

| Column | Type | Notes |
|--------|------|-------|
| `gst_rate_id` | bigint FK nullable | traceability only |
| `hsn_sac_code` | varchar(8) nullable | snapshot |
| `cgst_amount_paise` | bigint nullable | |
| `sgst_amount_paise` | bigint nullable | |
| `igst_amount_paise` | bigint nullable | |
| `cess_amount_paise` | bigint nullable | |
| `taxable_value_paise` | bigint nullable | tax-exclusive value |
| `gst_supply_type` | varchar(16) nullable | `intra_state` or `inter_state` |

These are nullable so existing orders and non-India installs are unaffected.

### 4.2 Additive columns on `Order`

| Column | Type | Notes |
|--------|------|-------|
| `business_date` | date nullable | tenant-timezone trading day, backfilled from `created_at` |
| `place_of_supply_state_code` | varchar(2) nullable | defaults to seller state for dine-in and takeaway |
| `buyer_gstin` | varchar(15) nullable | B2B invoice |
| `channel_explicit` | varchar(16) nullable | `dine_in`, `takeaway`, `delivery` |

`channel_explicit` exists because the current takeaway detection is name-based. It is populated by the UI and by a backfill heuristic, and the old heuristic stays as fallback.

---

## 5. Migration strategy

Migrations are Phase 2 work. The design constrains them:

| Step | Rule |
|------|------|
| 1 | Create new tables and nullable columns only |
| 2 | Backfill in batches with a recorded progress marker |
| 3 | Add indexes concurrently where supported |
| 4 | Enable feature flag `india_gst_enabled` per tenant |
| 5 | Dual-write during a transition window: legacy tax fields and GST fields both written |
| 6 | Switch reads to GST domain for enabled tenants |
| 7 | Remove dual-write only after a full financial period and a restore test |

Migration numbering follows the existing 14-digit timestamp convention. No migration may be edited after it ships.

### 5.1 Data integrity checks

- Every settled order in India mode has exactly one issued invoice or a recorded exemption.
- Per line: `gross_paise - discount_paise == taxable_value_paise + tax_total_paise == line_total_paise`.
- Per document: `taxable_value_paise + cgst_paise + sgst_paise + igst_paise + cess_paise + round_off_paise == total_paise`.
- Every allocated `doc_number` in `1 .. next_number - 1` exists exactly once in its series, including cancelled documents (query in `INDIA_GST_ARCHITECTURE.md` section 6.4).
- `payment_settlement_line` totals equal settlement gross within tolerance of zero paise.
- `day_close.gross_sales_paise` equals sum of settled order totals for that business date.

These become automated tests, not manual review steps.

---

## 6. Indexing and performance notes

| Query | Index |
|-------|-------|
| Invoices for a date range | `gst_document (tenant_id, business_date)` |
| Invoice by number | unique `(tenant_id, doc_type, full_number)` |
| Rate-wise GST report | `gst_document_line (tenant_id, total_rate_bp)` plus document join |
| HSN summary | `gst_document_line (tenant_id, hsn_sac_code)` |
| Payment reconciliation | `order_payment (tenant_id, provider, provider_reference)` |
| Webhook dedupe | unique `(tenant_id, provider, provider_event_id)` |
| Day close lookup | unique `(tenant_id, business_date)` |
| Offline sync | unique `(tenant_id, idempotency_key)` exists |

At pilot scale (a few thousand invoices per month) these are trivial. The design still avoids full scans in reports because a restaurant will notice a slow day-close.

---

## 7. Data lifecycle and retention

| Data | Retention | Mechanism |
|------|-----------|-----------|
| Orders and invoices | Minimum period set by CA guidance, default 8 years | Never hard-delete; soft delete only |
| Payment events | 2 years | Purge job after reconciliation closes |
| Audit events | Same as orders | Append-only |
| Print job payloads | 90 days | Purge completed jobs, keep counts |
| Backups | 30 daily plus 12 monthly | Rotation policy |
| Logs | 30 days | Rotation |
| Offline queue on device | Until synced plus 7 days | Client cleanup |

Retention is configuration, not code constants.

---

## 8. Open data questions

| ID | Question | Blocks |
|----|----------|--------|
| DQ-01 | Is per-leg invoicing required for split bills, or is one invoice per order with a payment summary acceptable? | `gst_document.order_payment_id` usage, ADR-0002 follow-up |
| DQ-02 | Does the pilot need B2B invoices with buyer GSTIN and reverse charge? | `buyer_gstin`, `reverse_charge` |
| DQ-03 | Are composition-scheme restaurants excluded entirely? | `gst_registration.registration_type` validation |
| DQ-04 | Should service charge be a taxable line with its own HSN/SAC? | `gst_document_line.line_kind` |
| DQ-05 | What is the exact round-off policy: per invoice or per line? | `round_off_paise` computation |
| DQ-06 | Is a separate `gst_return_period` table needed, or are reports computed from documents? | Reporting design |

These are answered in `INDIA_GST_ARCHITECTURE.md` where possible, and otherwise flagged for CA review.
