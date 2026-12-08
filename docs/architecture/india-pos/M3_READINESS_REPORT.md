# M3 GST Readiness Report

**Status:** Implementation-ready, pending CA approvals
**Date:** 2026-12-09
**Branch:** `india-pos-development`
**Base commit:** `15e78b1a2`

---

## 1. Executive Summary

The GST architecture is fully designed and documented. All data models, calculation rules, invoice lifecycle, numbering integrity, and API contracts are specified. The implementation is blocked **only** by written Chartered Accountant approvals for five pilot-blocking questions (GST-01, GST-02, GST-03, GST-04, GST-08).

No code has been implemented. The next phase (M3) will create:
- Database migrations for the India GST domain
- GST calculator service with integer basis-point arithmetic
- Product GST profile management API
- Invoice and credit-note issuance service
- Numbering and series allocation
- GST reports

---

## 2. Architecture Review

### 2.1 Domain Boundary (ADR-0002)

```
Core POS (unchanged)          India GST Domain (new)          Legacy (retained)
├── Order                     ├── Registration                  ├── Tax
├── OrderItem                 ├── Rate & components             ├── FiscalInvoice
└── OrderPayment              ├── Product classification        └── VeriFactu
                              ├── Calculator
                              ├── Invoice & credit note
                              ├── Series allocator
                              └── GST reports
```

**Rules enforced:**
- India mode never reads `Tax` for new orders
- India mode never writes `FiscalInvoice`
- Legacy tax fields remain populated for compatibility only
- Per-tenant flag selects mode; changes audited and only at period boundary

### 2.2 Canonical Rate Unit (ADR-0011)

| Concern | Rule |
|---------|------|
| Storage | `gst_rate_component.rate_bp` integer NOT NULL |
| Valid range | `0 <= rate_bp`; components above 100% require explicit validator |
| Display | `rate_percent = rate_bp / 100` at presentation edge only |
| Snapshot | `gst_document_line` stores `cgst_rate_bp`, `sgst_rate_bp`, `igst_rate_bp`, `cess_rate_bp`, `total_rate_bp` |

**Why basis points:**
- Every legal Indian rate is exact in bp: 0.25%=25bp, 2.5%=250bp, 5%=500bp, 12%=1200bp, 18%=1800bp, 28%=2800bp
- No fractional rates that cannot be represented in integer paise
- No unit conversion in calculation path

### 2.3 Price Semantics (Single Source of Truth)

| Field | Unit | Meaning |
|-------|------|---------|
| `OrderItem.price_cents` | paise | Tax-inclusive payable unit price; authoritative input to `order_due_cents` |
| `OrderItem.discount_cents` | paise | Tax-inclusive discount |
| `gst_document_line.unit_price_paise` | paise | Snapshot of tax-inclusive payable unit price |
| `gst_document_line.gross_paise` | paise | `quantity × unit_price_paise`, inclusive, before discount |
| `gst_document_line.discount_paise` | paise | Tax-inclusive allocated discount |
| `gst_document_line.taxable_value_paise` | paise | Tax-exclusive taxable value after discount |
| `gst_document_line.tax_total_paise` | paise | `cgst + sgst + igst + cess` |
| `gst_document_line.line_total_paise` | paise | `taxable_value + tax_total` = `gross - discount` |
| `gst_document.total_paise` | paise | `Σ line_total + round_off` = order's authoritative due |

`price_basis = exclusive` is **display only** -- never changes stored prices or `order_due_cents`.

### 2.4 Rounding (Integer Arithmetic Only)

**Convention:** Round half away from zero on magnitude.
- Compute on `abs(amount)`, apply half-away rule, reapply sign
- Credit notes mirror invoices exactly
- No Python `round()` (half-to-even) in GST path
- Cess computed first on taxable value; remainder split CGST (floor) / SGST (remainder)

### 2.5 Invoice State Machine

**Persisted:** `issued`, `cancelled` only
**Derived:** `printed` (print history), `credited` (linked credit notes)
**Removed:** `amended` -- corrections are cancellation or credit note + new document

### 2.6 Numbering Integrity

- Format: `{PREFIX}/{FY}/{NNNN}` (e.g., `INV/2026-2027/0042`)
- Cancelled documents **keep their numbers** -- sequence includes every allocated number
- Allocation: `UPDATE ... RETURNING` in same transaction as insert
- Integrity check verifies **every allocated number** (including cancelled):
  - `count(*) == next_number - 1`
  - `min(doc_number) == 1`
  - `max(doc_number) == next_number - 1`
  - `count(DISTINCT doc_number) == count(*)`
  - Every number in `1 .. next_number - 1` present

---

## 3. Data Model Summary

### 3.1 New Tables

| Table | Purpose | Key Constraints |
|-------|---------|-----------------|
| `gst_registration` | Restaurant GST identity | Unique `(tenant_id, gstin)`; one primary per tenant |
| `gst_rate` | Named rate bundles (e.g., "GST 5% food") | Unique `(tenant_id, code)` |
| `gst_rate_component` | CGST/SGST/IGST/cess per rate | Unique `(gst_rate_id, component)`; `rate_bp` integer |
| `product_gst_profile` | Product → rate + HSN + basis | Unique `(tenant_id, product_id)` |
| `gst_series` | Number series per FY per doc type | Unique `(tenant_id, doc_type, fy_label, prefix)` |
| `gst_document` | Invoice / credit note | Unique `(series_id, doc_number)`; `status` = `issued`/`cancelled` |
| `gst_document_line` | Line items with rate snapshots | FK to document; all rate components snapshotted in bp |

### 3.2 Additive Columns on Existing Tables

| Table | Columns | Notes |
|-------|---------|-------|
| `Order` | `business_date`, `place_of_supply_state_code`, `buyer_gstin`, `channel_explicit` | Nullable; backfilled |
| `OrderItem` | `gst_rate_id`, `hsn_sac_code`, `cgst_amount_paise`, `sgst_amount_paise`, `igst_amount_paise`, `cess_amount_paise`, `taxable_value_paise`, `gst_supply_type` | Nullable; dual-write during transition |

---

## 4. API Contracts

### 4.1 GST Registration
```
POST   /api/gst/registration              # Create/update registration
GET    /api/gst/registration              # Get primary registration
GET    /api/gst/registration/history      # Historical registrations
```

### 4.2 Rate Management
```
POST   /api/gst/rates                     # Create rate bundle
GET    /api/gst/rates                     # List rates
GET    /api/gst/rates/{id}                # Get rate with components
PUT    /api/gst/rates/{id}                # Update (creates new effective_from row)
DELETE /api/gst/rates/{id}                # Soft delete (set effective_to)
```

### 4.3 Product GST Profile
```
POST   /api/gst/products/{product_id}/profile    # Assign GST profile
GET    /api/gst/products/{product_id}/profile    # Get profile
PUT    /api/gst/products/{product_id}/profile    # Update profile
DELETE /api/gst/products/{product_id}/profile    # Remove profile
```

### 4.4 Invoice Issuance
```
POST   /api/gst/invoices/issue            # Issue invoice for order/payment
GET    /api/gst/invoices                  # List with filters
GET    /api/gst/invoices/{id}             # Get with lines
GET    /api/gst/invoices/{id}/print       # Print-ready payload
```

### 4.5 Credit Notes
```
POST   /api/gst/credit-notes              # Create credit note
GET    /api/gst/credit-notes              # List
GET    /api/gst/credit-notes/{id}         # Get with lines
```

### 4.6 Series Management
```
GET    /api/gst/series                    # List series
POST   /api/gst/series                    # Create series (auto on FY rollover)
GET    /api/gst/series/{id}/integrity     # Run integrity check
```

### 4.7 Reports
```
GET    /api/gst/reports/rate-summary      # Rate-wise tax summary
GET    /api/gst/reports/hsn-summary       # HSN/SAC summary
GET    /api/gst/reports/invoice-register  # Invoice register
GET    /api/gst/reports/credit-note-register
GET    /api/gst/reports/b2c-summary       # B2C slab summary
GET    /api/gst/reports/day-close         # Day close tax summary
GET    /api/gst/reports/payment-tax-reconciliation
```

---

## 5. Implementation Breakdown

### 5.1 Milestone Structure

| Sub-milestone | Scope | Est. Complexity |
|---------------|-------|-----------------|
| **M3a** Database & Migrations | All new tables, additive columns, indexes, integrity constraints | L |
| **M3b** GST Calculator Service | Rate arithmetic, extraction, rounding, cess, credit-note mirroring | M |
| **M3c** Rate & Profile Management API | CRUD for registration, rates, product profiles | M |
| **M3d** Invoice & Credit Note Service | Issuance, numbering, idempotency, snapshots, cancellation | L |
| **M3e** Series & Numbering | Series allocation, FY rollover, integrity check | M |
| **M3f** GST Reports | Rate-wise, HSN, invoice register, day-close, exports | M |
| **M3g** Integration & Tests | Order settlement hook, billing UI blocks, concurrent numbering | M |

### 5.2 Dependencies

```
M3a → M3b → M3c → M3d → M3e → M3f
                ↓
             M3g (parallel with M3d-f)
```

### 5.3 Migration Strategy

| Step | Action |
|------|--------|
| 1 | Create new tables (`gst_registration`, `gst_rate`, `gst_rate_component`, `gst_series`, `gst_document`, `gst_document_line`, `product_gst_profile`) |
| 2 | Add nullable additive columns to `Order` and `OrderItem` |
| 3 | Create indexes (concurrently where supported) |
| 4 | Backfill `Order.business_date` from `created_at` in tenant TZ |
| 5 | Backfill `OrderItem` additive columns from legacy `tax_rate_percent` |
| 6 | Seed default rate presets (labelled "verify with CA") |
| 7 | Add `india_gst_enabled` feature flag per tenant |
| 8 | Dual-write: legacy tax fields + GST fields during transition |
| 9 | Switch reads to GST domain for enabled tenants |
| 10 | Remove dual-write after full FY + restore test |

---

## 6. Test Strategy

### 6.1 Unit Tests (Calculator)

| Test | Pass Condition |
|------|----------------|
| Inclusive exact extraction | Taxable & components match worked example (Section 8.1) |
| Inclusive non-exact extraction | Half-paise rounds away from zero; deterministic split; sum invariant |
| Exclusive display basis | Stored price stays inclusive; `line_total == gross - discount` |
| Negative credit-note rounding | Credit of `-X` mirrors invoice for `+X` in absolute value |
| Inter-state selection | IGST used, CGST/SGST zero |
| Cess handling | Cess on taxable value first; components sum to tax total |
| Missing rate raises | Exception, no 21% fallback |
| Tie cases (2.5, 3.5) | Round away from zero on magnitude |

### 6.2 Integration Tests

| Test | Pass Condition |
|------|----------------|
| Missing profile blocks settlement | `422` with product list |
| Numbering under concurrency | 100 parallel settlements → 100 distinct consecutive numbers |
| Cancelled document keeps number | Row remains, status `cancelled`, integrity check passes |
| Integrity detects missing number | Deleted row makes check fail and block day close |
| Integrity detects duplicate | Duplicate `doc_number` fails even if unique index bypassed |
| Rollback consumes no number | Forced failure leaves `next_number` unchanged |
| FY rollover | New series starts at 1; old series checked independently |
| Credit note partial then full | Sum equals original, no over-credit |
| Immutability | Update of issued document amount rejected |
| Derived print/credit state | `is_printed`/`credit_state` match print history & linked credit notes |
| Report stability | Past-period report unchanged after rate change |
| Restore integrity | Restored database passes full numbering check |

### 6.3 UI Tests

| Test | Pass Condition |
|------|----------------|
| Billing blocks on missing GST profile | Clear product list shown, settlement disabled |
| Invoice preview matches print | GSTIN, number, HSN, taxable, tax split, place of supply |
| Credit note references original | Both document numbers on credit slip |
| Language switch preserves amounts | `₹1,23,456.78` stays identical in en/hi/mr |

---

## 7. Open Technical Ambiguities

| ID | Ambiguity | Impact | Resolution Path |
|----|-----------|--------|-----------------|
| TA-01 | Exact HSN/SAC for "restaurant service" vs "outdoor catering" | Rate classification | CA decision GST-02 |
| TA-02 | Whether takeaway is "supply of goods" or "service" | HSN + rate | CA decision GST-02 |
| TA-03 | Treatment of complimentary items (zero price) | Taxable value = 0 or MRP? | CA decision GST-08 |
| TA-04 | Round-off per invoice vs per line | Document vs line `round_off_paise` | CA decision GST-09 |
| TA-05 | Whether packaging charges are separate supply | Separate line or bundled | CA decision GST-12 |
| TA-06 | Split-bill per-leg vs single invoice | `order_payment_id` usage | DQ-01 / GST-13 |
| TA-07 | Composition scheme rate calculation | Different formula | CA decision GST-06 |

---

## 8. Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| CA answers delay M3 start | High | Schedule slip | Start M7 discovery in parallel; prepare implementation tasks |
| CA answer contradicts design | Medium | Rework calculator | Design uses configurable rates; only formula is fixed |
| Upstream merge conflicts on `Order`/`OrderItem` | Medium | Migration complexity | Additive columns only; no upstream column removal |
| Concurrent numbering under load | Low | Duplicate numbers | `UPDATE ... RETURNING` in single transaction; stress test |
| Devanagari on thermal printers | Medium | Unreadable receipts | M2b typography; test print in M7 discovery |

---

## 9. Sign-off Requirements

Before M3 implementation begins, the following must be recorded in the installation's configuration notes:

1. ⏳ **GST-01** -- Applicable rate(s) for F&B service, ITC position
2. ⏳ **GST-02** -- SAC/HSN codes for prepared food, beverages, packaged goods
3. ⏳ **GST-03** -- Place of supply for dine-in, takeaway, delivery
4. ⏳ **GST-04** -- Invoice series format, FY label, receipt as tax invoice
5. ⏳ **GST-08** -- Pre-supply vs post-supply discount treatment

Each requires written CA evidence (email/letter with CA registration number). **All five are pending -- no implementation until written answers received.**

---

## 10. Next Actions

1. **Immediate** -- Send CA decision register to Chartered Accountant
2. **Parallel** -- Begin M7 hardware/network discovery (independent of CA)
3. **On CA reply** -- Record answers, update decision register, begin M3a migrations
4. **No CA reply** -- Do not implement GST calculations; return explicit "not enabled" responses

---

**Prepared by:** Senior Software Engineer / Technical Lead  
**Review status:** Architecture complete, pending CA approvals