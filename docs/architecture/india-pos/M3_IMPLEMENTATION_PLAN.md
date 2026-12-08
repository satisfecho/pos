# M3 Implementation Plan

**Status:** Ready to execute upon CA approvals
**Date:** 2026-12-09
**Branch:** `india-pos-development`
**Base commit:** `15e78b1a2`

---

## 1. Milestone Overview

| Sub-milestone | Description | Dependencies | Est. Effort |
|---------------|-------------|--------------|-------------|
| **M3a** | Database schema & migrations | CA approvals (GST-01..04,08) | 3-4 days |
| **M3b** | GST calculator service | M3a | 2-3 days |
| **M3c** | Rate & profile management API | M3a | 2-3 days |
| **M3d** | Invoice & credit note service | M3b, M3c | 4-5 days |
| **M3e** | Series & numbering | M3a | 2-3 days |
| **M3f** | GST reports | M3d | 3-4 days |
| **M3g** | Integration, UI blocks, tests | M3d, M3f | 3-4 days |

**Total estimated:** 19-26 engineering days (sequential where dependent)

---

## 2. Detailed Work Breakdown

### M3a -- Database Schema & Migrations

#### 2.1 New Tables (Migration 1)

```sql
-- gst_registration
CREATE TABLE gst_registration (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    gstin varchar(15) NOT NULL,
    legal_name varchar(255) NOT NULL,
    trade_name varchar(255),
    state_code varchar(2) NOT NULL,
    address_line1 varchar(255) NOT NULL,
    address_line2 varchar(255),
    city varchar(120) NOT NULL,
    pincode varchar(10) NOT NULL,
    registration_type varchar(32) NOT NULL DEFAULT 'regular',
    is_primary boolean NOT NULL DEFAULT false,
    effective_from date NOT NULL,
    effective_to date,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX ux_gst_registration_tenant_gstin
    ON gst_registration (tenant_id, gstin);
CREATE UNIQUE INDEX ux_gst_registration_tenant_primary
    ON gst_registration (tenant_id)
    WHERE is_primary AND effective_to IS NULL;
```

```sql
-- gst_rate
CREATE TABLE gst_rate (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    code varchar(32) NOT NULL,
    name varchar(128) NOT NULL,
    hsn_sac_code varchar(8) NOT NULL,
    supply_type varchar(16) NOT NULL DEFAULT 'service',
    price_basis varchar(16) NOT NULL DEFAULT 'inclusive',
    is_nil_rated boolean NOT NULL DEFAULT false,
    is_exempt boolean NOT NULL DEFAULT false,
    reverse_charge boolean NOT NULL DEFAULT false,
    effective_from date NOT NULL,
    effective_to date,
    created_at timestamptz NOT NULL DEFAULT now(),
    -- Unique per tenant per effective period (allows rate history with same code)
    UNIQUE (tenant_id, code, effective_from)
);
```

```sql
-- gst_rate_component
CREATE TABLE gst_rate_component (
    id bigserial PRIMARY KEY,
    gst_rate_id bigint NOT NULL REFERENCES gst_rate(id) ON DELETE CASCADE,
    component varchar(16) NOT NULL CHECK (component IN ('cgst','sgst','igst','cess')),
    rate_bp integer NOT NULL CHECK (rate_bp >= 0),
    is_active boolean NOT NULL DEFAULT true,
    UNIQUE (gst_rate_id, component)
);
```

```sql
-- product_gst_profile
CREATE TABLE product_gst_profile (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    product_id bigint NOT NULL REFERENCES product(id),
    gst_rate_id bigint REFERENCES gst_rate(id),
    hsn_sac_code varchar(8),
    price_basis varchar(16),
    effective_from date NOT NULL,
    effective_to date,
    created_at timestamptz NOT NULL DEFAULT now(),
    -- Unique per tenant per product per effective period (allows GST profile history)
    UNIQUE (tenant_id, product_id, effective_from)
);
```

```sql
-- gst_series
CREATE TABLE gst_series (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    doc_type varchar(16) NOT NULL CHECK (doc_type IN ('invoice','credit_note')),
    fy_label varchar(9) NOT NULL,
    prefix varchar(16) NOT NULL DEFAULT 'INV',
    next_number integer NOT NULL DEFAULT 1,
    number_width smallint NOT NULL DEFAULT 4,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, doc_type, fy_label, prefix)
);
```

```sql
-- gst_document
CREATE TABLE gst_document (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    doc_type varchar(16) NOT NULL CHECK (doc_type IN ('invoice','credit_note')),
    series_id bigint NOT NULL REFERENCES gst_series(id),
    doc_number integer NOT NULL,
    full_number varchar(64) NOT NULL,
    order_id bigint REFERENCES "order"(id),
    order_payment_id bigint REFERENCES order_payment(id),
    original_document_id bigint REFERENCES gst_document(id),
    issued_at timestamptz NOT NULL DEFAULT now(),
    business_date date NOT NULL,
    fy_label varchar(9) NOT NULL,
    place_of_supply_state_code varchar(2) NOT NULL,
    supply_type varchar(16) NOT NULL CHECK (supply_type IN ('intra_state','inter_state')),
    seller_gstin varchar(15) NOT NULL,
    seller_legal_name varchar(255) NOT NULL,
    seller_state_code varchar(2) NOT NULL,
    buyer_name varchar(255),
    buyer_gstin varchar(15),
    buyer_state_code varchar(2),
    taxable_value_paise bigint NOT NULL,
    discount_paise bigint NOT NULL DEFAULT 0,
    cgst_paise bigint NOT NULL DEFAULT 0,
    sgst_paise bigint NOT NULL DEFAULT 0,
    igst_paise bigint NOT NULL DEFAULT 0,
    cess_paise bigint NOT NULL DEFAULT 0,
    round_off_paise bigint NOT NULL DEFAULT 0,
    total_paise bigint NOT NULL,
    currency_code varchar(3) NOT NULL DEFAULT 'INR',
    status varchar(16) NOT NULL CHECK (status IN ('issued','cancelled')) DEFAULT 'issued',
    cancelled_at timestamptz,
    cancelled_reason varchar(255),
    reason varchar(255),
    hash varchar(64) NOT NULL,
    prev_hash varchar(64),
    print_count integer NOT NULL DEFAULT 0,
    created_by_user_id bigint NOT NULL REFERENCES "user"(id)
);

CREATE UNIQUE INDEX ux_gst_document_tenant_type_full
    ON gst_document (tenant_id, doc_type, full_number);
CREATE UNIQUE INDEX ux_gst_document_series_number
    ON gst_document (series_id, doc_number);
CREATE INDEX ix_gst_document_tenant_bdate
    ON gst_document (tenant_id, business_date);
CREATE INDEX ix_gst_document_tenant_fy_type
    ON gst_document (tenant_id, fy_label, doc_type);
```

```sql
-- gst_document_line
CREATE TABLE gst_document_line (
    id bigserial PRIMARY KEY,
    tenant_id bigint NOT NULL REFERENCES tenant(id),
    document_id bigint NOT NULL REFERENCES gst_document(id) ON DELETE CASCADE,
    order_item_id bigint REFERENCES orderitem(id),
    line_kind varchar(16) NOT NULL CHECK (line_kind IN ('item','fee','tip','round_off','discount')),
    description varchar(255) NOT NULL,
    hsn_sac_code varchar(8) NOT NULL,
    quantity integer NOT NULL,
    unit_price_paise bigint NOT NULL,
    gross_paise bigint NOT NULL,
    discount_paise bigint NOT NULL DEFAULT 0,
    taxable_value_paise bigint NOT NULL,
    cgst_rate_bp integer NOT NULL DEFAULT 0,
    sgst_rate_bp integer NOT NULL DEFAULT 0,
    igst_rate_bp integer NOT NULL DEFAULT 0,
    cess_rate_bp integer NOT NULL DEFAULT 0,
    total_rate_bp integer NOT NULL DEFAULT 0,
    cgst_paise bigint NOT NULL DEFAULT 0,
    sgst_paise bigint NOT NULL DEFAULT 0,
    igst_paise bigint NOT NULL DEFAULT 0,
    cess_paise bigint NOT NULL DEFAULT 0,
    tax_total_paise bigint NOT NULL DEFAULT 0,
    line_total_paise bigint NOT NULL DEFAULT 0
);

CREATE INDEX ix_gst_document_line_document
    ON gst_document_line (document_id);
CREATE INDEX ix_gst_document_line_tenant_hsn
    ON gst_document_line (tenant_id, hsn_sac_code);
CREATE INDEX ix_gst_document_line_tenant_rate
    ON gst_document_line (tenant_id, total_rate_bp);
```

#### 2.2 Additive Columns (Migration 2)

```sql
-- Order additive columns
ALTER TABLE "order" ADD COLUMN business_date date;
ALTER TABLE "order" ADD COLUMN place_of_supply_state_code varchar(2);
ALTER TABLE "order" ADD COLUMN buyer_gstin varchar(15);
ALTER TABLE "order" ADD COLUMN channel_explicit varchar(16);

-- OrderItem additive columns
ALTER TABLE orderitem ADD COLUMN gst_rate_id bigint REFERENCES gst_rate(id);
ALTER TABLE orderitem ADD COLUMN hsn_sac_code varchar(8);
ALTER TABLE orderitem ADD COLUMN cgst_amount_paise bigint;
ALTER TABLE orderitem ADD COLUMN sgst_amount_paise bigint;
ALTER TABLE orderitem ADD COLUMN igst_amount_paise bigint;
ALTER TABLE orderitem ADD COLUMN cess_amount_paise bigint;
ALTER TABLE orderitem ADD COLUMN taxable_value_paise bigint;
ALTER TABLE orderitem ADD COLUMN gst_supply_type varchar(16);

-- Indexes
CREATE INDEX ix_order_tenant_bdate ON "order" (tenant_id, business_date);
CREATE INDEX ix_orderitem_tenant_gst ON orderitem (tenant_id, gst_rate_id);
```

#### 2.3 Backfill & Feature Flag (Migration 3)

```sql
-- Backfill Order.business_date from created_at in tenant timezone
-- Backfill OrderItem additive columns from legacy tax_rate_percent
-- Seed default rate presets (labelled "verify with CA")
-- Add india_gst_enabled feature flag to tenant settings
```

---

### M3b -- GST Calculator Service

**Location:** `back/app/gst_calculator.py`

#### 2.1 Core Functions

```python
# Integer arithmetic only -- no float, no Decimal
def round_half_away(numerator: int, denominator: int) -> int:
    """Round half away from zero on magnitude."""
    sign = -1 if numerator < 0 else 1
    n = abs(numerator)
    q, r = divmod(n, denominator)
    if 2 * r >= denominator:
        q += 1
    return sign * q

def extract_tax_inclusive(net_paise: int, total_rate_bp: int) -> tuple[int, int]:
    """Return (taxable_value_paise, tax_total_paise) for inclusive price."""
    taxable = round_half_away(net_paise * 10000, 10000 + total_rate_bp)
    tax_total = net_paise - taxable
    return taxable, tax_total

def compute_components(taxable_paise: int, cgst_bp: int, sgst_bp: int,
                       igst_bp: int, cess_bp: int) -> tuple[int, int, int, int, int]:
    """
    Compute tax components per the documented rule:
    1. Cess is computed FIRST on taxable value (round half away from zero)
    2. Remaining tax = taxable * (cgst_bp + sgst_bp + igst_bp) / 10000
    3. For intra-state: CGST = floor(remaining/2), SGST = remaining - CGST
       For inter-state: IGST = remaining
    """
    # 1. Cess first (computed on taxable value)
    cess = round_half_away(taxable_paise * cess_bp, 10000)
    
    # 2. Remaining rate (total minus cess)
    remaining_rate_bp = cgst_bp + sgst_bp + igst_bp
    
    # 3. Remaining tax amount (exact, no independent rounding)
    if igst_bp:  # Inter-state
        igst = round_half_away(taxable_paise * igst_bp, 10000)
        cgst = sgst = 0
    else:  # Intra-state
        # Split on magnitude, then reapply sign
        remaining = round_half_away(taxable_paise * (cgst_bp + sgst_bp), 10000)
        cgst = remaining // 2
        sgst = remaining - cgst
        igst = 0
    
    tax_total = cgst + sgst + igst + cess
    return cgst, sgst, igst, cess, tax_total

def compute_line(net_paise: int, cgst_bp: int, sgst_bp: int,
                 igst_bp: int, cess_bp: int) -> dict:
    """Full line calculation returning all components."""
    total_bp = cgst_bp + sgst_bp + igst_bp + cess_bp
    taxable, tax_total = extract_tax_inclusive(net_paise, total_bp)
    cgst, sgst, igst, cess, _ = compute_components(taxable, cgst_bp, sgst_bp, igst_bp, cess_bp)
    
    # Verify sum invariant
    assert cgst + sgst + igst + cess == tax_total, (taxable, tax_total, cgst, sgst, igst, cess)
    
    return {
        'taxable_value_paise': taxable,
        'tax_total_paise': tax_total,
        'cgst_paise': cgst,
        'sgst_paise': sgst,
        'igst_paise': igst,
        'cess_paise': cess,
        'line_total_paise': taxable + tax_total,
    }
```

#### 2.2 Unit Tests (Pytest)

```python
def test_inclusive_exact():
    # 236.00 * 2, 18% (9+9) -> taxable 40000, tax 7200, cgst 3600, sgst 3600
    res = compute_line(47200, 900, 900, 0, 0)
    assert res['taxable_value_paise'] == 40000
    assert res['cgst_paise'] == 3600
    assert res['sgst_paise'] == 3600
    assert res['line_total_paise'] == 47200

def test_inclusive_non_exact():
    # 99.00, 5% (2.5+2.5) -> taxable 9429, tax 471, cgst 235, sgst 236
    res = compute_line(9900, 250, 250, 0, 0)
    assert res['taxable_value_paise'] == 9429
    assert res['cgst_paise'] == 235
    assert res['sgst_paise'] == 236
    assert res['line_total_paise'] == 9900

def test_credit_note_mirror():
    # Credit of -X mirrors invoice for +X
    pos = compute_line(47200, 900, 900, 0, 0)
    neg = compute_line(-47200, 900, 900, 0, 0)
    for k in pos:
        assert neg[k] == -pos[k], f"{k}: {neg[k]} != -{pos[k]}"

def test_inter_state():
    # IGST only
    res = compute_line(70800, 0, 0, 1800, 0)
    assert res['cgst_paise'] == 0
    assert res['sgst_paise'] == 0
    assert res['igst_paise'] == 10800

def test_with_cess():
    # 28% + 12% cess
    res = compute_line(14000, 1400, 1400, 0, 1200)
    assert res['cess_paise'] == 1200
    assert res['cgst_paise'] == 1400
    assert res['sgst_paise'] == 1400

def test_tie_rounding():
    """Half paise rounds away from zero."""
    # 2.5 paise -> 3 (away from zero)
    assert round_half_away(25, 10) == 3
    assert round_half_away(-25, 10) == -3
```

---

### M3c -- Rate & Profile Management API

**Router:** `back/app/gst_routes.py`

#### 2.1 Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/gst/registration` | Create/update primary registration |
| GET | `/gst/registration` | Get current registration |
| POST | `/gst/rates` | Create rate bundle with components |
| GET | `/gst/rates` | List all rates for tenant |
| GET | `/gst/rates/{id}` | Get rate with components |
| PUT | `/gst/rates/{id}` | Close current, create new effective_from |
| POST | `/gst/products/{product_id}/profile` | Assign GST profile to product |
| GET | `/gst/products/{product_id}/profile` | Get product GST profile |
| PUT | `/gst/products/{product_id}/profile` | Update profile |
| DELETE | `/gst/products/{product_id}/profile` | Remove profile |

#### 2.2 Validation Rules

- GSTIN format: 15 chars, state code = first 2 digits
- Rate components: exactly one of (cgst+sgst) or igst per rate
- Rate BP must be exact basis points (no fractional bp)
- HSN/SAC: 4-8 digits
- Product profile: one per tenant per product

---

### M3d -- Invoice & Credit Note Service

**Service:** `back/app/gst_invoice_service.py`

#### 2.1 Invoice Issuance

```python
def issue_invoice(
    session: Session,
    tenant_id: int,
    user_id: int,
    order_id: int | None = None,
    order_payment_id: int | None = None,
) -> GstDocument:
    """
    Idempotent: keyed by (tenant_id, order_id) or (tenant_id, order_payment_id).
    Returns existing document if already issued.
    Exactly one of order_id or order_payment_id must be provided.
    """
    assert (order_id is None) != (order_payment_id is None), "Exactly one of order_id or order_payment_id required"
    # 1. Validate India mode enabled
    # 2. Load order + items with GST profiles
    # 3. Verify all items have GST profile
    # 4. Determine place of supply & supply type
    # 5. Allocate series number (UPDATE ... RETURNING in same tx)
    # 6. Compute lines using calculator
    # 7. Compute document totals + round_off
    # 8. Verify total_paise == order_due_cents
    # 9. Snapshot all rates, HSN, GSTIN, addresses
    # 10. Compute hash chain (prev_hash from last document)
    # 11. Insert document + lines in single transaction
    # 12. Return document
```

#### 2.2 Credit Note Issuance

```python
def issue_credit_note(
    session: Session,
    tenant_id: int,
    original_document_id: int,
    reason: str,
    lines: list[CreditNoteLineInput],
    user_id: int
) -> GstDocument:
    """
    - Verify original is 'issued' and not fully credited
    - Recompute tax using original document's SNAPSHOT rates (not current)
    - Amount <= original taxable + tax - prior credits
    - Create in credit_note series
    - Link via original_document_id
    """
```

#### 2.3 Cancellation

```python
def cancel_document(
    session: Session,
    tenant_id: int,
    document_id: int,
    reason: str,
    user_id: int
) -> GstDocument:
    """
    - Only within same financial period
    - Status -> 'cancelled', set cancelled_at, cancelled_reason
    - Document keeps its number (integrity check must pass)
    - No financial reversal -- use credit note for that
    """
```

---

### M3e -- Series & Numbering

**Service:** `back/app/gst_series_service.py`

```python
def get_next_number(session: Session, series_id: int) -> int:
    """Atomic allocation: UPDATE ... SET next_number = next_number + 1 RETURNING next_number"""
    result = session.exec(
        text("""
            UPDATE gst_series
            SET next_number = next_number + 1
            WHERE id = :id
            RETURNING next_number
        """),
        {"id": series_id}
    ).one()
    return result - 1  # returned value is AFTER increment

def get_or_create_series(session: Session, tenant_id: int, doc_type: str, fy_label: str) -> GstSeries:
    """Find active series or create new for FY."""
    # ...

def run_integrity_check(session: Session, tenant_id: int) -> list[IntegrityIssue]:
    """Run the full integrity check query from INDIA_GST_ARCHITECTURE.md section 6.4."""
    # Returns list of issues; non-empty blocks day close
```

---

### M3f -- GST Reports

**Router:** `back/app/gst_report_routes.py`

| Report | Query Pattern | Output |
|--------|---------------|--------|
| Rate-wise summary | `gst_document_line` grouped by `total_rate_bp` + component bp | CGST/SGST/IGST/Cess per rate |
| HSN/SAC summary | `gst_document_line` grouped by `hsn_sac_code` | Taxable, tax per HSN |
| Invoice register | `gst_document` ordered by `business_date`, `doc_number` | Date, number, party, total, status |
| Credit note register | `gst_document` where `doc_type='credit_note'` | Linked original, amounts |
| B2C small summary | Rate + value slabs | GSTR-1 B2C format |
| Day close tax summary | `day_close` + document join | Daily control |
| Payment-tax reconciliation | `order_payment` + document join | Cash-up |

**Export:** CSV/Excel with stable column names.

---

### M3g -- Integration & UI

| Task | Description |
|------|-------------|
| Settlement hook | On order fully paid → `gst_invoice_service.issue_invoice()` |
| Billing UI block | If any item lacks `product_gst_profile` → 422 with product list |
| Invoice preview | `/api/gst/invoices/{id}/print` → HTML/ESC-POS payload |
| Language invariance | Amounts identical in en/hi/mr (format service tested) |
| Concurrent numbering test | 100 parallel settlements → 100 distinct consecutive numbers |
| Print content test | GSTIN, number, HSN, taxable, tax split, place of supply present |

---

## 3. Database Migration Sequence

| Order | File | Description |
|-------|------|-------------|
| 1 | `20261209120000_create_gst_tables.sql` | All 7 new tables |
| 2 | `20261209120001_add_gst_columns.sql` | Additive columns on Order, OrderItem |
| 3 | `20261209120002_seed_default_rates.sql` | Default rate presets (labelled "verify with CA") |
| 4 | `20261209120003_add_feature_flag.sql` | `india_gst_enabled` tenant setting |
| 5 | `20261209120004_backfill_business_date.sql` | Backfill Order.business_date from created_at |
| 6 | `20261209120005_backfill_orderitem_gst.sql` | Backfill OrderItem additive columns from legacy tax |

---

## 4. Configuration

```env
# config.env additions
PRODUCT_EDITION=india
# GST feature flag (per-tenant, set via Settings UI)
# INDIA_GST_ENABLED=false  # default; enabled after GST profile complete

# Default rate presets (overridden by CA answers)
# GST_DEFAULT_RATES_JSON='[{"code":"GST5_FOOD","name":"GST 5% Food","components":{"cgst":250,"sgst":250},"hsn_sac":"996331","price_basis":"inclusive"}]'
```

---

## 5. Test Execution Commands

```bash
# Unit tests (calculator)
docker exec pos-back python -m pytest tests/test_gst_calculator.py -v

# Integration tests (numbering, invoicing)
docker exec pos-back python -m pytest tests/test_gst_invoice.py tests/test_gst_numbering.py -v

# API tests
docker exec pos-back python -m pytest tests/test_gst_routes.py -v

# Report tests
docker exec pos-back python -m pytest tests/test_gst_reports.py -v

# Full GST suite
docker exec pos-back python -m pytest tests/test_gst*.py -v

# Frontend i18n parity
cd front && python ../scripts/check-i18n-locale-parity.py

# Build verification
cd front && npm run build
```

---

## 6. Rollout Plan

| Phase | Action | Gate |
|-------|--------|------|
| 1 | Deploy migrations to test DB | Migrations pass clean |
| 2 | Seed default rates, verify calculator | Unit tests 100% pass |
| 3 | Enable `india_gst_enabled` for test tenant | Integration tests pass |
| 4 | Issue test invoices, verify numbering | No gaps, no duplicates |
| 5 | Run integrity check, verify day-close block | Check passes |
| 6 | Print test receipts, verify Devanagari | Manual verification |
| 7 | CA reviews test output | Written sign-off |
| 8 | Enable for pilot tenant | Pilot begins |

---

## 7. Rollback Procedure

If critical issue discovered post-deployment:

1. Disable `india_gst_enabled` flag for affected tenant
2. Legacy `Tax` and `FiscalInvoice` paths remain functional
3. Additive columns preserve data; no data loss
4. If migration must be reverted: `python -m app.migrate --down <version>`
5. Full database restore from backup (tested in M10)

---

**Prepared by:** Senior Software Engineer / Technical Lead  
**Status:** Awaiting CA approvals to begin M3a