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

#### 3.1.1 Canonical rate unit

The canonical unit for a GST rate, in storage and in every calculation, is **integer basis points (bp)**, where `1 bp = 0.01 percentage point` and `10000 bp = 100 percent`.

| Concern | Rule |
|---------|------|
| Storage | `gst_rate_component.rate_bp integer NOT NULL`, one row per component |
| Valid range | `0 <= rate_bp`; a component above 100 percent requires an explicit validator rule, not a silent accept |
| Display | `rate_percent = rate_bp / 100`, formatted at the presentation edge only |
| Snapshot | `gst_document_line` stores `cgst_rate_bp`, `sgst_rate_bp`, `igst_rate_bp`, `cess_rate_bp`, and `total_rate_bp` |
| Total rate | `total_rate_bp = cgst_rate_bp + sgst_rate_bp + igst_rate_bp + cess_rate_bp` |

Why integer bp rather than `numeric(7,4)` percent:

- Every legal Indian rate is an exact number of bp: 0.25 percent = 25 bp, 2.5 percent = 250 bp, 5 percent = 500 bp, 12 percent = 1200 bp, 18 percent = 1800 bp, 28 percent = 2800 bp, and cess in whole or 0.25 percent steps.
- A percentage column invites a fractional rate that cannot be represented in integer paise arithmetic, which then forces a rounding decision nobody recorded.
- The calculation path never converts units, so there is no conversion bug to test.

**Conversion, if a percentage value is ever accepted at an input boundary:** `rate_bp = round_half_away_from_zero(rate_percent × 100)`, and the input is rejected when `rate_percent × 100` is not an integer (that is, when the value has more than two decimal places). Conversion happens once, at the boundary; nothing downstream sees a percentage. The earlier `numeric(7,4)` model is superseded by ADR-0011.

### 3.2 Rates are configuration, not code

Legal rates change. The code must not contain a rate table that requires a release to update.

- Default presets are seeded at onboarding and clearly labelled "verify with your CA".
- Every preset is editable by the owner.
- An issued document stores the rate that was used, so a later change never rewrites history.
- A rate change creates a new `gst_rate` row with `effective_from`, and closes the previous row with `effective_to`.

### 3.3 Price basis and price semantics

Two supported display bases, per product, defaulting from the rate:

| Basis | Meaning | Calculation |
|-------|---------|-------------|
| `inclusive` | Menu price already contains GST | Taxable value is extracted from gross |
| `exclusive` | Menu price excludes GST | Tax is added to the price |

**Storage contract (authoritative):** stored unit prices are always tax-inclusive payable amounts. This is what upstream already does (`back/app/price_display.py`: "Stored and billed amounts stay tax-inclusive") and `order_due_cents` depends on it.

| Field | Unit | Meaning |
|-------|------|---------|
| `OrderItem.price_cents` | paise | Tax-inclusive payable price per unit. Authoritative input to `order_due_cents` |
| `OrderItem.discount_cents` | paise | Tax-inclusive discount applied to that line |
| `gst_document_line.unit_price_paise` | paise | Snapshot of the tax-inclusive payable unit price |
| `gst_document_line.gross_paise` | paise | `quantity × unit_price_paise`, tax-inclusive, before discount |
| `gst_document_line.discount_paise` | paise | Tax-inclusive discount allocated to the line |
| `gst_document_line.taxable_value_paise` | paise | Tax-exclusive taxable value after discount |
| `gst_document_line.tax_total_paise` | paise | `cgst + sgst + igst + cess` |
| `gst_document_line.line_total_paise` | paise | `taxable_value + tax_total`, equals `gross - discount` |
| `gst_document.total_paise` | paise | `Σ line_total + round_off`; must equal the order's authoritative due |

`price_basis = exclusive` is a **display** mode only. It changes labels (`display_price_cents = price_cents - extracted_tax`) and never changes `price_cents`, `gross_paise`, `line_total_paise`, or `order_due_cents`. The GST document does not have a second, exclusive-only price interpretation.

Identity that must hold per line: `gross_paise - discount_paise == taxable_value_paise + tax_total_paise == line_total_paise`. At document level: `total_paise == Σ line_total_paise + round_off_paise`.

#### 3.3.1 Worked price examples

All amounts in paise. GST 18 percent intra-state (9 + 9), so `total_rate_bp = 1800`.

| Case | Input | Gross | Discount | Taxable | CGST | SGST | Line total |
|------|-------|-------|----------|---------|------|------|-----------|
| Inclusive | unit 236.00, qty 2 | 47200 | 0 | 40000 | 3600 | 3600 | 47200 |
| Inclusive + 10 percent line discount | unit 236.00, qty 2 | 47200 | 4720 | 36000 | 3240 | 3240 | 42480 |
| Exclusive | base 200.00, qty 3 (stored inclusive unit 236.00) | 70800 | 0 | 60000 | 5400 | 5400 | 70800 |
| Exclusive + 10 percent line discount | base 200.00, qty 3, discount on gross | 70800 | 7080 | 54000 | 4860 | 4860 | 63720 |

The exclusive rows show the same arithmetic as inclusive rows: the stored unit price is inclusive, so tax is extracted, not added. The exclusive *display* base is `taxable_value / quantity` (200.00 in the no-discount row, 180.00 after the 10 percent discount), computed for the label only.


### 3.4 Rounding

Money is integer paise. Rounding must be deterministic, documented, and identical on every terminal.

**Convention: round half away from zero, on the magnitude.**

- Compute on `abs(amount)`, apply the half-away rule, then reapply the sign.
- A credit note for the same magnitude therefore reverses the original exactly; a negative amount never rounds to a different absolute value than its positive twin.
- Do not use Python `round()` for GST arithmetic: it rounds half to even, so `2.5` and `3.5` go different ways. Legacy `tax_amount_cents_inclusive` keeps its current behaviour and is not authoritative in India mode.

Integer helper (no float, no `Decimal`):

```
round_half_away(numerator, denominator):
    # both integers, denominator > 0
    sign = -1 if numerator < 0 else 1
    n = abs(numerator)
    q, r = divmod(n, denominator)
    if 2 * r >= denominator:
        q += 1
    return sign * q
```

Order of operations per line:

1. `gross = quantity × unit_price_paise`.
2. `net = gross - discount_paise`.
3. `taxable_value = round_half_away(net × 10000, 10000 + total_rate_bp)`.
4. `tax_total = net - taxable_value`.
5. `cess = round_half_away(taxable_value × cess_rate_bp, 10000)`. Cess is computed first, on taxable value.
6. `remaining = tax_total - cess`.
7. Split on the **magnitude**, then reapply the sign, so a credit mirrors its invoice: `cgst_mag = abs(remaining) // 2`, `sgst_mag = abs(remaining) - cgst_mag`, then `cgst = sign(remaining) × cgst_mag`, `sgst = sign(remaining) × sgst_mag`. Inter-state: `igst = remaining`.
8. `line_total = taxable_value + tax_total`. This equals `net` by construction.

Document level:

9. `total_paise = Σ line_total + round_off_paise`.
10. Rupee round-off is applied once, at document level: `round_off_paise = nearest_whole_rupee(Σ line_total) - Σ line_total`.

Invariants enforced before insert:

- Per line: `taxable_value + cgst + sgst + igst + cess == line_total` and `line_total == gross - discount`.
- Per document: `taxable_value + cgst + sgst + igst + cess + round_off_paise == total_paise`.
- Per document: `total_paise == order_due_cents` when the document covers the whole order.

No component is rounded independently in a way that lets the sum drift. The remainder assignment in step 7 absorbs the odd paise, so the split is exact and reproducible.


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

## 5. Invoice lifecycle and state machine

**Persisted states: `issued` and `cancelled` only.** Everything else is derived.

```mermaid
stateDiagram-v2
  [*] --> draft_ui: billing screen composes a draft in memory (no row)
  draft_ui --> issued: allocate number, insert, commit
  draft_ui --> [*]: abandoned before settlement (no number consumed)
  issued --> cancelled: void within the financial period, with reason and permission
  issued --> [*]
  cancelled --> [*]
  issued --> credited: derived when a credit note references it
  credited --> [*]
```

| State | Persisted? | Source of truth |
|-------|-----------|-----------------|
| `draft` | No | In-memory billing state. A `gst_document` row exists only after issuance |
| `issued` | Yes | `gst_document.status` |
| `cancelled` | Yes | `gst_document.status` plus `cancelled_at`, `cancelled_reason` |
| `printed` | No | Derived from print history (`print_job` rows referencing the document, or `print_count > 0`) |
| `credited` | No | Derived from linked credit notes (`gst_document.original_document_id`), as `none`, `partial`, or `full` |
| `amended` | Removed | An issued document is immutable; a correction is a credit note plus, if needed, a new document |

Rules:

1. A document is `issued` only after a number is allocated and the row is committed in the same transaction.
2. Issued documents are immutable except for `status`, `print_count`, and cancellation metadata. Amounts, rates, and parties never change.
3. Cancellation is allowed only within the same financial period and with a reason and permission. After that, a credit note is the only path.
4. A credit note always references the original document and is itself a `gst_document` with `doc_type = credit_note` in its own series.
5. A document is never deleted, including cancelled documents.
6. Reprinting changes `print_count` only; it is not a state transition.

**`amended` is not a state.** It implied editing a legal document in place. In this design a correction is always either (a) cancellation inside the period, which keeps the number consumed and visible, or (b) a credit note against the original. If a corrected invoice is required, the operator issues a credit note and a new invoice; the original and the credit note both remain in the register.

**API, reporting, and UI agreement:**

- `GET` document responses return the persisted `status` plus derived read-only fields `is_printed`, `print_count`, `credited_paise`, and `credit_state` (`none` / `partial` / `full`). No consumer infers a state from `print_count` itself.
- Reports filter on persisted `status` and join credit notes; a cancelled document is excluded from outward supply but stays visible in the invoice register.
- The UI shows `Issued`, `Cancelled`, `Reprinted`, and `Credit note issued (₹X)` labels derived from those fields. The UI never writes a derived state.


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
4. A cancelled document **keeps its number**. Cancellation is a status change on an existing row; it never frees, reuses, or deletes a number. The sequence therefore contains every number ever allocated, whatever the document's current status.
5. A failed transaction must not consume a number. Allocation happens in the same transaction as document insert, so a rollback returns the number.
6. On 1 April, a new series row is created with `next_number = 1`. The previous series is closed (`is_active = false`), not reset. The old series keeps its own `next_number` and its own numbers.
7. Manual override of a number is forbidden. A correction is a credit note.
8. If the database is restored, the series counter is restored with it, so numbering stays consistent with allocated documents.

### 6.3 Multi-terminal safety

Number allocation is a single `UPDATE ... RETURNING` on the series row inside the issuing transaction. Two terminals settling at the same instant serialize on that row and receive different numbers. No application-level lock is needed.

`next_number` means "the next number to allocate". Allocated numbers are therefore `1 .. next_number - 1`.

### 6.4 Numbering integrity check

The check verifies **every allocated number**, not the count of issued documents. A cancelled document still occupies its number, so comparing `count(status = 'issued')` to `max(doc_number)` is wrong and must not be used.

For each series (including closed series), the check asserts all of:

| Assertion | Catches |
|-----------|---------|
| `count(*) == next_number - 1` | Missing rows, extra rows, wrong counter |
| `min(doc_number) == 1` | Truncated or re-based series |
| `max(doc_number) == next_number - 1` | Counter ahead of or behind the rows |
| `count(DISTINCT doc_number) == count(*)` | Duplicate numbers, if a constraint was bypassed |
| every `doc_number` in `1 .. next_number - 1` is present | Any hole, including one left by a cancelled document that was wrongly deleted |

Reference query:

```sql
SELECT s.id,
       s.doc_type,
       s.fy_label,
       s.next_number,
       count(d.id)                AS rows,
       count(DISTINCT d.doc_number) AS distinct_numbers,
       min(d.doc_number)          AS lo,
       max(d.doc_number)          AS hi
FROM gst_series s
LEFT JOIN gst_document d ON d.series_id = s.id
GROUP BY s.id, s.doc_type, s.fy_label, s.next_number
HAVING count(d.id) <> s.next_number - 1
    OR count(DISTINCT d.doc_number) <> count(d.id)
    OR min(d.doc_number) IS DISTINCT FROM 1
    OR max(d.doc_number) IS DISTINCT FROM s.next_number - 1;
```

A non-empty result raises an alert and blocks day close until explained.

What each failure means:

- **Missing number:** a row was deleted or an insert committed outside the allocating transaction. Investigate before any further issuance in that series.
- **Duplicate number:** a constraint was bypassed or two series rows collided. Stop issuance; a manual database edit is the only cause.
- **Cancelled documents:** expected to be present and counted. A cancelled document that is missing from the sequence is the failure, not the cancellation itself.
- **Transaction rollback:** expected to leave no row and no counter advance, because both happen in one transaction. A counter advance without a row is a missing-number failure.
- **Database restore:** the check runs on start. It passes only if the restored counter and rows agree; it never "repairs" the counter by bumping it.
- **Series rollover:** each series is checked independently. Numbers never continue across financial years, so cross-series gaps are not a failure.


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

**Pilot-blocking** means no tax invoice may be issued until the CA answer is written down and recorded in the installation's configuration notes. **Feature-blocking** means the core pilot can proceed with that feature explicitly disabled. **Non-blocking** means it is an administrative or future item.

| ID | Assumption to verify | Blocks core pilot? | Feature blocked | Excludable from pilot? | Required written CA evidence |
|----|----------------------|--------------------|-----------------|------------------------|------------------------------|
| GST-01 | Applicable GST rate for the restaurant's food and beverage service, including whether ITC is claimed | Yes | Calculator and every invoice | No. Tax is the product | Rate schedule with SAC, effective date, and ITC position |
| GST-02 | Correct SAC or HSN codes for prepared food, beverages, and packaged goods | Yes | Line classification, HSN reports | No for the rate table; packaged goods can be excluded | SAC for restaurant service plus any HSN list |
| GST-03 | Place of supply for dine-in, takeaway, and delivery in the restaurant's state | Yes | CGST/SGST versus IGST split | Dine-in and takeaway only; delivery can be excluded | Written confirmation of intra-state treatment for the stated service |
| GST-04 | Invoice series and numbering format, and whether the POS receipt is the tax invoice | Yes | Invoice issuance | No | Approved number format, FY label, and statement that the receipt is the tax invoice |
| GST-05 | Whether a dynamic or static B2C QR is required at the restaurant's turnover | No | Receipt QR block | Yes, with written confirmation that it is not required at this turnover | Turnover threshold applicability statement |
| GST-06 | Composition scheme eligibility and whether it must be blocked | No | Composition mode | Yes. Pilot supports the regular scheme only | Confirmation that the restaurant is not, and will not be, in composition during the pilot |
| GST-07 | Service charge applicability and GST treatment | No | Service charge line | Yes. Service charge disabled | Statement on applicability and, if applicable, its tax base |
| GST-08 | Discount treatment: pre-supply discount versus post-supply credit note | Yes | Discounts and credit notes | No. Discounts are a core POS function; only pre-supply discounts can ship without an answer | Rule for pre-supply versus post-supply, and the credit-note reporting period |
| GST-09 | Round-off policy acceptability | No | Document round-off | Yes, if the CA accepts per-invoice round-off | Written acceptance of per-invoice rupee round-off |
| GST-10 | E-invoice threshold and timeline for this restaurant | No | E-invoice submission | Yes. No e-invoice code in the pilot | Threshold and timeline statement |
| GST-11 | Record retention period and format | No | Retention policy | Yes. Operator policy, not code | Retention period and acceptable format |
| GST-12 | Treatment of tips, delivery fees, and packaging charges | No | Charges model | Yes. Delivery, packaging, and tips disabled or untaxed per answer | Tax-base statement per charge type |
| GST-13 | Whether split-bill per-leg invoicing is acceptable, or one invoice per order is required | No | Per-leg invoicing | Yes. One invoice per order is the pilot default | Statement on split-bill invoicing |
| GST-14 | Credit note time limits and reporting period | No | Credit-note reporting | Partly. Pilot can restrict cancellation to the same business day and same period | Time limit and reporting-period rule |

Blocking set for the pilot: **GST-01, GST-02, GST-03, GST-04, GST-08**. The remaining items either disable a feature or are recorded as pilot exclusions in the sign-off. No unresolved assumption is implemented silently: a blocked feature returns an explicit "not enabled for this installation" response rather than a guessed calculation.

Each item becomes an acceptance question in the pilot sign-off, with the CA's answer recorded in the installation's configuration notes.


---

## 13. Test plan

| Test | Type | Pass condition |
|------|------|----------------|
| Inclusive exact extraction | Unit | Taxable and components match the worked example |
| Inclusive non-exact extraction | Unit | Half-paise rounds away from zero; deterministic split; sum invariant holds |
| Exclusive display basis | Unit | Stored price stays inclusive; `line_total == gross - discount`; `order_due_cents` unchanged |
| Negative credit-note rounding | Unit | Credit of `-X` mirrors the invoice for `+X` in absolute value |
| Inter-state selection | Unit | IGST used, CGST and SGST zero |
| Cess handling | Unit | Cess computed on taxable value first; components sum to tax total |
| Missing profile blocks settlement | Integration | `422` with product list |
| Missing rate raises, never defaults | Unit | Exception, no 21 percent fallback |
| Numbering under concurrency | Integration | 100 parallel settlements produce 100 distinct consecutive numbers |
| Cancelled document keeps its number | Integration | Row remains, status `cancelled`, integrity check passes |
| Integrity detects a missing number | Integration | Deleted row makes the check fail and block day close |
| Integrity detects a duplicate | Integration | Duplicate `doc_number` fails even if the unique index is bypassed |
| Rollback consumes no number | Integration | Forced failure leaves `next_number` unchanged |
| FY rollover | Integration | New series starts at 1; old series checked independently |
| Credit note partial then full | Integration | Sum equals original, no over-credit |
| Immutability | Integration | Update of issued document amount rejected |
| Derived print and credit state | Integration | `is_printed` and `credit_state` match print history and linked credit notes |
| Report stability | Integration | Past-period report unchanged after rate change |
| Restore integrity | System | Restored database passes the full numbering check |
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
