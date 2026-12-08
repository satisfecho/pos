# India POS - GST and Invoicing Architecture

**Status:** Phase 1 design baseline. No GST code changed, no rates hard-coded, no legal claim made.
**Companion:** `DATA_MODEL_DESIGN.md`, `PAYMENT_ARCHITECTURE.md`, `adr/ADR-0002-gst-domain-boundary.md`

---

## 1. What exists today (verified)

| Concern | Implementation | Limitation for India |
|---------|----------------|----------------------|
| Tax rate | `Tax` with a single `rate_percent` integer, validity dates | Cannot express CGST plus SGST plus IGST plus cess |
| Product rate | `Product.tax_id` | One rate reference, no HSN/SAC |
| Default rate | `Tenant.default_tax_id` | One tenant-wide default |
| Line snapshot | `OrderItem.tax_id`, `tax_rate_percent`, `tax_amount_cents` | Single rate and single tax amount |
| Display mode | `Tenant.price_display_mode` (`inclusive` or `exclusive`) | Display only; storage is always inclusive |
| Invoice | `FiscalInvoice` with `series`, `doc_number`, `full_number`, `mode`, `status`, hash chain | VeriFactu shape: one rate per line, Spanish assumptions |
| Invoice builder | `fiscal_invoice_service.build_fiscal_line_items` | Missing rate silently defaults to 21 percent, a Spanish standard |
| Amount source | `order_fiscal_amount_cents` uses `order_due_cents` | Good: invoice amount equals payable amount |
| Reports | Generic sales and tax reports | No rate-wise, HSN-wise, or GSTR-oriented output |

### 1.1 Verified consumer assumptions that block a naive extension

1. `build_fiscal_line_items` treats `item.tax_rate_percent` as the whole tax rate and computes a single tax amount.
2. The VeriFactu payload expects a Spanish schema and a 21 percent fallback.
3. Reports group by `tax_rate_percent`, which would collapse CGST and SGST into one number.
4. `Tax.rate_percent` is an integer, so a 2.5 percent component cannot be stored without changing the type.

These are why the India domain is separate rather than an in-place extension. ADR-0002 records the decision and the rejected alternatives.

---

## 2. Domain boundary

```mermaid
flowchart LR
  subgraph core [Core POS - unchanged]
    Ord[Order and OrderItem]
    Pay[OrderPayment ledger]
  end
  subgraph india [India GST domain - new]
    Reg[Registration]
    Rate[Rate and components]
    Prof[Product classification]
    Calc[Calculator]
    Doc[Invoice and credit note]
    Ser[Series allocator]
    Rep[GST reports]
  end
  subgraph legacy [Legacy tax - retained]
    Tax[Tax table]
    Fis[VeriFactu invoice]
  end
  Ord --> Calc
  Pay --> Doc
  Calc --> Doc
  Rate --> Calc
  Prof --> Calc
  Reg --> Doc
  Ser --> Doc
  Doc --> Rep
  Tax -. not used in India mode .-> Ord
  Fis -. Spain only .-> Ord
```

Rules:

1. India mode never reads `Tax` for new orders.
2. India mode never writes `FiscalInvoice`.
3. Legacy tax fields on `OrderItem` remain populated for compatibility and are not authoritative in India mode.
4. Switching a tenant between modes requires an explicit, audited configuration change and a new financial period. No mid-day switch.

---

## 3. Tax model

### 3.1 Components

India GST on a line is a set of components:

| Component | When it applies |
|-----------|-----------------|
| CGST | Intra-state supply, central share |
| SGST | Intra-state supply, state share |
| IGST | Inter-state supply, full rate |
| Cess | Where the goods attract compensation cess |

A rate bundle has either `cgst + sgst` or `igst`, never both. The validator enforces that.

### 3.2 Rates are configuration, not code

Legal rates change. The code must not contain a rate table that requires a release to update.

- Default presets are seeded at onboarding and clearly labelled "verify with your CA".
- Every preset is editable by the owner.
- An issued document stores the rate that was used, so a later change never rewrites history.
- A rate change creates a new `gst_rate` row with `effective_from`, and closes the previous row with `effective_to`.

### 3.3 Price basis

Two supported bases, per product, defaulting from the rate:

| Basis | Meaning | Calculation |
|-------|---------|-------------|
| `inclusive` | Menu price already contains GST | Taxable value is extracted from gross |
| `exclusive` | Menu price excludes GST | Tax is added to the price |

Existing upstream behavior stores inclusive amounts. India mode keeps the same storage contract for order lines: `OrderItem.price_cents` remains the amount the customer pays per unit. When the basis is `exclusive`, the UI shows the base price and adds tax at the line and bill level, while the stored line total still reflects the payable gross. This keeps `order_due_cents` unchanged.

### 3.4 Rounding

Money is integer paise. Rounding rules must be deterministic and documented:

1. Extract or add tax per line using integer arithmetic.
2. For inclusive lines: `taxable = round(gross * 100 / (100 + total_rate))`, where `total_rate` is the sum of components in basis points.
3. `tax_total = gross - taxable`.
4. For intra-state: `cgst = tax_total // 2`, `sgst = tax_total - cgst`.
5. Document total is the sum of line totals.
6. Invoice round-off to the nearest rupee is applied once at document level and stored in `round_off_paise`.

No component is rounded independently in a way that lets the sum drift from the document total. The invariant `taxable + cgst + sgst + igst + cess + round_off == total` is enforced before insert.

---

## 4. Place of supply

Place of supply decides intra-state versus inter-state.

| Scenario | Seller state | Place of supply | Supply type |
|----------|--------------|-----------------|-------------|
| Dine-in at the restaurant | Restaurant state | Restaurant location | Intra-state |
| Takeaway at the counter | Restaurant state | Restaurant location | Intra-state |
| Delivery within the same state | Restaurant state | Delivery address state | Intra-state |
| Delivery to another state | Restaurant state | Delivery address state | Inter-state |
| B2B invoice to another state | Restaurant state | Recipient state | Inter-state |

For the pilot:

- Dine-in and takeaway are always intra-state relative to the restaurant's registered state.
- Delivery is out of the pilot's core promise but the model supports it.
- The state is stored on `gst_document.place_of_supply_state_code`, not derived at report time.

**Legal assumption:** the treatment above must be confirmed for the restaurant's specific service classification. See section 12.

---

## 5. Invoice lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> issued: allocate number and persist
  issued --> printed: receipt printed
  issued --> cancelled: void before reporting, with reason
  issued --> credited: credit note issued
  credited --> [*]
  cancelled --> [*]
  printed --> credited: later refund
  printed --> [*]
```

Rules:

1. A document is `issued` only after a number is allocated and the row is committed.
2. Issued documents are immutable except for status, print count, and cancellation metadata.
3. Cancellation is allowed only within the same financial period and with a reason and permission. After that, a credit note is the only path.
4. A credit note always references the original document.
5. A document is never deleted.

### 5.1 Issuance trigger

| Event | Document |
|-------|----------|
| Order becomes fully paid | Invoice for the order, unless per-leg mode is enabled |
| Payment leg captured, per-leg mode enabled | Invoice for that leg |
| Refund | Credit note |
| Cancellation before payment | No document, or cancelled draft |
| Cancellation after invoice | Credit note, not deletion |

The pilot default is **one invoice per order**. Per-leg invoicing is configurable and flagged as a CA decision (DQ-01).

### 5.2 Idempotency

Issuance is keyed by `(tenant_id, order_id)` for order-level mode and `(tenant_id, order_payment_id)` for leg-level mode, with a partial unique index on non-cancelled documents. A retry returns the existing document.

---

## 6. Numbering and financial year

### 6.1 Format

```
{PREFIX}/{FY}/{NNNN}
```

Example: `INV/2026-2027/0042`. Maximum 16 characters per Rule 46(b); the validator rejects longer values.

### 6.2 Rules

1. One series per document type per financial year.
2. Financial year runs 1 April to 31 March, labelled `2026-2027`.
3. Numbers are consecutive within a series with no gaps caused by application logic.
4. A failed transaction must not consume a number. Allocation happens in the same transaction as document insert, so a rollback returns the number.
5. On 1 April, a new series row is created with `next_number = 1`. The previous series is closed, not reset.
6. Manual override of a number is forbidden. A correction is a credit note.
7. If the database is restored, the series counter is restored with it, so numbering stays consistent with issued documents.

### 6.3 Multi-terminal safety

Number allocation is a single `UPDATE ... RETURNING` on the series row inside the issuing transaction. Two terminals settling at the same instant serialize on that row and receive different numbers. No application-level lock is needed.

### 6.4 Gap investigation

A daily integrity check verifies that the count of issued documents in a series equals the highest number. A mismatch raises an alert and blocks day close until explained. This catches manual database edits and restore mistakes.

---

## 7. Credit notes

| Field | Rule |
|-------|------|
| Series | Separate `credit_note` series per FY |
| Reference | `original_document_id` mandatory |
| Amount | At most the original taxable value and tax, minus prior credits |
| Reason | Mandatory, from a controlled list plus free text |
| Tax | Recomputes the tax reversal using the original document's snapshot, not current rates |
| Print | Credit slip with both document numbers |
| Reporting | Reduces outward supply in the period of issue |

Partial credit notes are supported. A full refund of a partially credited invoice requires the sum of credits to equal the original.

---

## 8. Example calculations

All amounts in paise. `total_rate` in basis points, for example 5 percent is 500.

### 8.1 Intra-state, inclusive, exact

Item price 236.00 inclusive, GST 18 percent (9 plus 9).

| Step | Value |
|------|-------|
| Gross | 23600 |
| Total rate | 1800 bp |
| Taxable | `round(23600 * 10000 / 11800)` = 20000 |
| Tax total | 3600 |
| CGST | 1800 |
| SGST | 1800 |
| Document total | 23600 |
| Round off | 0 |

### 8.2 Intra-state, inclusive, non-exact

Item price 99.00 inclusive, GST 5 percent (2.5 plus 2.5).

| Step | Value |
|------|-------|
| Gross | 9900 |
| Total rate | 500 bp |
| Taxable | `round(9900 * 10000 / 10500)` = 9429 |
| Tax total | 471 |
| CGST | 235 |
| SGST | 236 |
| Document total | 9900 |

The half-paise split is resolved deterministically: CGST gets the floor, SGST gets the remainder. The rule is documented so two terminals never disagree.

### 8.3 Inter-state, exclusive

Item base price 200.00 exclusive, IGST 18 percent.

| Step | Value |
|------|-------|
| Base | 20000 |
| Tax | 3600 |
| Taxable | 20000 |
| IGST | 3600 |
| Document total | 23600 |

### 8.4 Multi-line bill with discount and round-off

| Line | Gross | Discount | Taxable | CGST | SGST | Total |
|------|-------|----------|---------|------|------|-------|
| A, 5 percent | 10500 | 500 | 9524 | 238 | 238 | 10000 |
| B, 18 percent | 23600 | 0 | 20000 | 1800 | 1800 | 23600 |
| Total | 34100 | 500 | 29524 | 2038 | 2038 | 33600 |

Discount is allocated proportionally before tax extraction. Document round-off to the nearest rupee: 33600 is already a whole rupee amount, so round off is 0. If the total were 33640, round off would be -40 and the payable would be 33600.

### 8.5 Cess example

Item with 28 percent GST plus 12 percent cess, price 140.00 inclusive.

| Step | Value |
|------|-------|
| Gross | 14000 |
| Total rate | 4000 bp |
| Taxable | `round(14000 * 10000 / 14000)` = 10000 |
| Total tax | 4000 |
| CGST | 1400 |
| SGST | 1400 |
| Cess | 1200 |
| Total | 14000 |

### 8.6 Split bill invoice

Order total 1000.00, split into two legs of 500.00. In order-level mode, one invoice for 1000.00 with a payment summary listing both legs. In per-leg mode, two invoices of 500.00 each, each with its own number, and the order carries both references.

---

## 9. Reports

| Report | Grouping | Use |
|--------|----------|-----|
| Rate-wise summary | GST rate and component | GSTR-3B preparation |
| HSN/SAC summary | HSN or SAC | GSTR-1 HSN table |
| Invoice register | Date and number | Audit and CA review |
| Credit note register | Date and number | Reduction of liability |
| B2C small summary | Rate and value slab | GSTR-1 B2C section support |
| Day close tax summary | Business date | Daily control |
| Payment and tax reconciliation | Method and tax | Cash-up |

Reports read only issued documents and their snapshots. They never recompute from current rates. A report run for a past period returns the same numbers regardless of later configuration changes.

### 9.1 Export

CSV and Excel export with stable column names. The accountant can map to the filing utility. Direct GSTR filing is out of pilot scope.

---

## 10. Future e-invoice

E-invoice becomes mandatory above a turnover threshold. The design keeps the door open:

| Requirement | Design provision |
|-------------|------------------|
| Structured document with IRN and QR | `gst_document` already stores a full snapshot and hash |
| IRP credentials per tenant | `payment_provider_config` pattern can be reused for an `einvoice` provider |
| Submission status | Add `irn`, `ack_no`, `ack_date`, `qr_payload`, `submission_status` columns when needed |
| Cancellation window | Document status machine already supports cancellation with reason |
| B2B fields | `buyer_gstin` and `place_of_supply_state_code` exist |

No e-invoice code in the pilot. The point is that the data model does not need to be rewritten later.

---

## 11. Failure modes and controls

| Failure | Consequence | Control |
|---------|-------------|---------|
| Missing GST profile on a product | Wrong or zero tax | Billing UI blocks settlement and lists offending products |
| Missing rate on a line | Silent 21 percent default from legacy code | India calculator raises an error; never falls back |
| Series row locked by a long transaction | Settlement waits | Short transaction; timeout and retry |
| Duplicate issuance on retry | Two invoices | Partial unique index plus idempotent return |
| Rate changed mid-day | Two rates for the same item | Snapshot per line; no retroactive change |
| Clock wrong | Wrong business date and FY | NTP check, monotonic guard, warning at day close |
| Restore from backup | Duplicate numbers | Numbering restored with data; integrity check on start |
| Manual DB edit | Gaps or duplicates | Daily integrity check blocks day close |

---

## 12. Legal assumptions requiring verification

This section is a checklist for a Chartered Accountant. Nothing here is asserted as law.

| ID | Assumption to verify | Consequence if wrong |
|----|----------------------|----------------------|
| GST-01 | The applicable GST rate for the restaurant's food and beverage service, including whether ITC is claimed | Wrong rate on every invoice |
| GST-02 | The correct SAC or HSN codes for prepared food, beverages, and any packaged goods sold | Wrong classification in reports |
| GST-03 | Place of supply for dine-in, takeaway, and delivery in the restaurant's state | Wrong CGST/SGST vs IGST split |
| GST-04 | Invoice series and numbering format compliance, including whether the POS receipt is the tax invoice | Invalid invoices |
| GST-05 | Whether a dynamic or static B2C QR is required at the restaurant's turnover | Non-compliant receipt |
| GST-06 | Composition scheme eligibility and whether it must be blocked | Wrong tax treatment |
| GST-07 | Service charge applicability and GST treatment | Under- or over-collection |
| GST-08 | Discount treatment: pre-supply discount versus post-supply credit note | Wrong taxable value |
| GST-09 | Round-off policy acceptability | Minor mismatch with filing |
| GST-10 | E-invoice threshold and timeline for this restaurant | Future non-compliance |
| GST-11 | Record retention period and format | Audit risk |
| GST-12 | Treatment of tips, delivery fees, and packaging charges | Wrong tax base |
| GST-13 | Whether split-bill per-leg invoicing is acceptable, or one invoice per order is required | Wrong document count |
| GST-14 | Credit note time limits and reporting period | Invalid credit claims |

Each item becomes an acceptance question in the pilot sign-off, with the CA's answer recorded in the installation's configuration notes.

---

## 13. Test plan

| Test | Type | Pass condition |
|------|------|----------------|
| Inclusive exact extraction | Unit | Taxable and components match the worked example |
| Inclusive non-exact extraction | Unit | Deterministic split, sum invariant holds |
| Exclusive addition | Unit | Total equals base plus tax |
| Inter-state selection | Unit | IGST used, CGST and SGST zero |
| Cess handling | Unit | Cess stored and reported separately |
| Missing profile blocks settlement | Integration | `422` with product list |
| Missing rate raises, never defaults | Unit | Exception, no 21 percent fallback |
| Numbering under concurrency | Integration | 100 parallel settlements produce 100 distinct consecutive numbers |
| FY rollover | Integration | New series starts at 1 on 1 April |
| Credit note partial then full | Integration | Sum equals original, no over-credit |
| Immutability | Integration | Update of issued document amount rejected |
| Report stability | Integration | Past-period report unchanged after rate change |
| Restore integrity | System | Restored database passes numbering check |
| Print content | Manual | GSTIN, number, HSN, taxable, tax split, place of supply present |

---

## 14. Open GST questions

| ID | Question | Blocks |
|----|----------|--------|
| GQ-01 | One invoice per order or per payment leg by default? | `gst_document` issuance mode |
| GQ-02 | Are B2B invoices with buyer GSTIN needed in the pilot? | `buyer_gstin`, reverse charge |
| GQ-03 | Does the restaurant sell packaged goods that need a different HSN and rate? | Product classification UI |
| GQ-04 | Is a service charge levied, and how is it taxed? | Charges model |
| GQ-05 | Is round-off per invoice acceptable, or must each line be a whole rupee? | Calculator |
| GQ-06 | Which printer output is the legal tax invoice: thermal receipt, emailed PDF, or both? | Print and email design |
| GQ-07 | Is a separate GST return period entity needed, or are reports enough? | Reporting scope |
