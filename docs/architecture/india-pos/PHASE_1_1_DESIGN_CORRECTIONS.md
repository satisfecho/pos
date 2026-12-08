# Phase 1.1 - Design corrections

**Status:** Complete. Documentation only. No application code, migration, or runtime configuration changed in this phase.
**Date:** 2026-12-09
**Scope:** Part A of the M1/M2 task. Corrections to the Phase 1 India POS architecture.
**Baseline:** Phase 1 commit `32d52efbc`.

---

## 1. Summary

Phase 1 produced a coherent design with five defects that would have produced wrong money, invalid invoices, or contradictory plans if implemented as written:

1. GST rate units disagreed between the storage model, the formula, and the worked examples.
2. Price fields had no single agreed meaning across the order ledger and the GST document.
3. The numbering integrity check compared issued-document count to the highest number, which breaks as soon as a document is cancelled.
4. The invoice state machine mixed persisted and derived states and included an `amended` state that implies editing a legal document.
5. The roadmap and the report disagreed about M1/M2 ordering, and Marathi had one undifferentiated acceptance state.

This phase corrects all five, classifies the GST legal questions, records the open brand inputs, and preserves the ADR convention by superseding ADR-0008 point 4 with a new ADR rather than rewriting it.

---

## 2. Findings and corrections

### A1. GST rate units and arithmetic

**Finding.** `gst_rate_component.rate_percent` was `numeric(7,4)` percent, but section 3.4 called `total_rate` "basis points" and divided by `100`. The worked examples divided by `11800`, which is the basis-point form. The document contradicted itself, and a fractional percentage could not be represented exactly in integer paise.

**Correction.**

- Canonical unit is **integer basis points**: `gst_rate_component.rate_bp integer`, `10000 bp = 100 percent`.
- Percentage is derived for display only: `rate_percent = rate_bp / 100`.
- Inclusive extraction is `taxable_value = round_half_away(net * 10000, 10000 + total_rate_bp)`.
- Rounding is **half away from zero on the magnitude**, implemented with integer `divmod`; no float, no `Decimal`, no Python `round()`.
- Cess is computed first on taxable value; the remainder is split CGST (floor) and SGST (remainder), or IGST.
- Snapshots use `*_rate_bp` columns on `gst_document_line`.
- Legacy `tax_amount_cents_inclusive` keeps Python `round()` and is documented as not authoritative in India mode.

**Verification.** Every worked example in `INDIA_GST_ARCHITECTURE.md` section 8 was recomputed with the integer helper; see section 4 of this file.

### A2. Price semantics

**Finding.** `gst_document_line.unit_price_paise` was described as "snapshot, price basis as configured", which could be read as tax-exclusive under `exclusive` mode. `OrderItem.price_cents` is always tax-inclusive. Two interpretations of the same bill would then exist.

**Correction.** One storage contract:

| Field | Meaning |
|-------|---------|
| `OrderItem.price_cents` | Tax-inclusive payable unit price; authoritative input to `order_due_cents` |
| `gst_document_line.unit_price_paise` | Snapshot of the same tax-inclusive unit price |
| `gross_paise` | `quantity * unit_price_paise`, inclusive, before discount |
| `discount_paise` | Tax-inclusive allocated discount |
| `taxable_value_paise` | `gross - discount`, tax-exclusive |
| `line_total_paise` | `taxable_value + tax_total`, equals `gross - discount` |
| `gst_document.total_paise` | `sum(line_total) + round_off`; equals `order_due_cents` for an order-level invoice |

`exclusive` is a **display basis only**. It never changes a stored price, a line total, or `order_due_cents`. Four worked examples were added: inclusive, exclusive, inclusive with discount, exclusive with discount.

### A3. Invoice numbering integrity

**Finding.** Section 6.4 checked that "the count of issued documents equals the highest number". A cancelled document consumes a number but is not `issued`, so the check would fail on the first cancellation, or worse, pass after a deleted cancelled row.

**Correction.** The check verifies every allocated number in every series, including cancelled documents:

- `count(*) == next_number - 1`
- `min(doc_number) == 1`
- `max(doc_number) == next_number - 1`
- `count(DISTINCT doc_number) == count(*)`
- every number in `1 .. next_number - 1` is present

The reference SQL and the failure semantics for missing, duplicate, cancelled, rollback, restore, and rollover cases are in `INDIA_GST_ARCHITECTURE.md` section 6.4. A unique `(series_id, doc_number)` constraint was added to the data model.

### A4. Invoice state machine

**Finding.** Three documents disagreed. `DATA_MODEL_DESIGN.md` persisted `issued`, `cancelled`, `amended`. `INDIA_GST_ARCHITECTURE.md` used a diagram with `draft`, `printed`, `credited`, `amended`. `UI_UX_SPECIFICATION.md` listed "Draft, issued, printed, cancelled, credited". `amended` had no definition.

**Correction.**

- **Persisted:** `issued`, `cancelled`. Nothing else.
- **Derived:** `printed` (print history or `print_count`), `credited` / `partial` / `full` (linked credit notes), `credited_paise`.
- **Draft:** in-memory billing state, never a `gst_document` row; abandoning it consumes no number.
- **`amended` removed.** A correction is cancellation inside the period or a credit note against the original, plus a new document when a corrected invoice is required. The original and credit note both remain in the register.
- API, reporting, and UI rules were written to agree: responses expose persisted `status` plus derived read-only fields; reports filter on persisted status and join credit notes; the UI never writes a derived state.

### A5. GST legal question classification

**Finding.** GST-01 to GST-14 were listed as assumptions with a consequence, but not classified by pilot impact or excludability.

**Correction.** Each question now records whether it blocks the core pilot, which feature it blocks, whether that feature can be excluded, and the required written CA evidence. The pilot-blocking set is **GST-01, GST-02, GST-03, GST-04, GST-08**. The rest disable a feature or are recorded pilot exclusions. No unresolved assumption is implemented silently: a blocked feature returns an explicit "not enabled for this installation" response.

### A6. M1/M2 dependency

**Finding.** The report recommended M1 and M2 in parallel; the roadmap said M2 depends on M1 "for font hosting". Both cannot be true.

**Correction.** M2 is split into two sub-steps:

- **M2a** locale, currency, money, and date. No dependency. Runs in parallel with M1.
- **M2b** typography integration. Depends on M1 (brand/font interface and the UQ-02 licence decision).

The roadmap, dependency graph, report recommendation, and parallel-track list now agree.

### A7. Marathi acceptance

**Finding.** The requirements list Marathi as a pilot language; the smallest-pilot section permits deferring it. One acceptance state hid the difference between "the JSON parses" and "a native speaker approved the copy".

**Correction.** Three states, defined in `UI_UX_SPECIFICATION.md` section 5.1:

- **MR-1** technical completeness: `mr.json` with exact key parity, `mr-IN` registered, build clean. Required for M2.
- **MR-2** human translation review: native reviewer signs off the pilot screens. Required before Marathi is shown without a preview label.
- **MR-3** pilot release approval: product owner approves. Required before Marathi is counted as a supported pilot language.

If MR-2 or MR-3 is not met, the pilot launches with English and Hindi and Marathi is hidden or labelled preview. An unreviewed translation is never described as production-ready.

### A8. Unresolved brand inputs

**Finding.** UQ-01 (final product name and palette) and UQ-02 (Devanagari font redistribution licence) are open. Phase 1 did not say what ships in the meantime.

**Correction.** M1 ships a **marked development placeholder**:

- Display name `India POS`, existing token palette, system font stack.
- No invented logo, wordmark, or palette is committed; text-only branding.
- No font binary is bundled until UQ-02 produces a verified redistribution licence. The `typography` interface exists so the swap is configuration, not code.
- `/brand.json` carries `status: "development-placeholder"`.
- Runtime values are validated as data: no HTML, no event handlers, no `javascript:` URLs, strict colour pattern.

### A9. Documentation completion

Produced this file, corrected the affected documents, and added ADR-0011. See section 5.

---

## 3. Decisions still awaiting the product owner or CA

| ID | Owner | Decision | Consequence while open |
|----|-------|----------|------------------------|
| UQ-01 | Product owner | Final product name and brand palette | Placeholder `India POS` and existing palette ship in M1 |
| UQ-02 | Product owner / legal | Devanagari font with a redistribution licence | No font bundled; system stack used; M2b font swap deferred |
| GST-01 | CA | Applicable F&B rate and ITC position | Blocks the calculator and every invoice |
| GST-02 | CA | SAC/HSN codes for food, beverages, packaged goods | Blocks line classification and HSN reports |
| GST-03 | CA | Place of supply for dine-in, takeaway, delivery | Blocks the CGST/SGST versus IGST decision |
| GST-04 | CA | Invoice series, number format, whether the receipt is the tax invoice | Blocks invoice issuance |
| GST-08 | CA | Pre-supply versus post-supply discount treatment | Blocks discounts and credit-note reporting |
| MR-2 | Native Marathi reviewer | Translation review of pilot screens | Marathi hidden or labelled preview |
| MR-3 | Product owner | Pilot approval of the Marathi surface | Marathi not counted as a supported pilot language |
| SQ-06 | Engineering | Approved backend dependency scanner | Backend dependency audit remains a release gate; not run in this phase |

No unresolved tax assumption is implemented. GST work does not start until GST-01, GST-02, GST-03, GST-04, and GST-08 have written answers.

---

## 4. Arithmetic verification

All values in paise, 18 percent intra-state (9 + 9), `total_rate_bp = 1800`, rounding half away from zero on the magnitude.

| Case | Gross | Discount | Net | Taxable | Tax | CGST | SGST | Line total |
|------|-------|----------|-----|---------|-----|------|------|-----------|
| Inclusive 236.00 x 2 | 47200 | 0 | 47200 | 40000 | 7200 | 3600 | 3600 | 47200 |
| Inclusive 236.00 x 2, 10 percent | 47200 | 4720 | 42480 | 36000 | 6480 | 3240 | 3240 | 42480 |
| Exclusive base 200.00 x 3 | 70800 | 0 | 70800 | 60000 | 10800 | 5400 | 5400 | 70800 |
| Exclusive base 200.00 x 3, 10 percent | 70800 | 7080 | 63720 | 54000 | 9720 | 4860 | 4860 | 63720 |
| Non-exact inclusive 99.00, 5 percent | 9900 | 0 | 9900 | 9429 | 471 | 235 | 236 | 9900 |
| Cess 140.00, 28 + 12 percent | 14000 | 0 | 14000 | 10000 | 4000 | 1400 | 1400 | 14000 (cess 1200) |

The integer helper was executed against these inputs during this phase; the sums satisfy `taxable + cgst + sgst + igst + cess == line_total` and `line_total == net` in every row. A negative credit note computes on the absolute amount and reapplies the sign, so it mirrors the invoice.

---

## 5. Documents and ADRs affected

| Document | Change |
|----------|--------|
| `INDIA_GST_ARCHITECTURE.md` | Canonical bp unit and conversion; price semantics and four worked examples; integer rounding helper; state machine; numbering integrity; GST classification; test plan |
| `DATA_MODEL_DESIGN.md` | `rate_bp` column; `*_rate_bp` line snapshots; `status` enum reduced to `issued`/`cancelled`; derived-state table; numbering integrity; price-field definitions; report index |
| `UI_UX_SPECIFICATION.md` | Persisted and derived invoice states; placeholder brand values; font table (no bundled binary); Marathi acceptance states; UQ status |
| `PRODUCT_REQUIREMENTS.md` | FR-LOC-03 acceptance staging; FR-GST-08 wording; FR-MENU-02 display-only exclusive basis; FR-BRAND-03 backend gate |
| `IMPLEMENTATION_ROADMAP.md` | M2 split into M2a/M2b; dependency graph; parallel tracks; Marathi scope; recommendation |
| `PHASE_1_ARCHITECTURE_REPORT.md` | Recommendation and deferred list aligned with the roadmap |
| `adr/ADR-0008-money-precision-and-currency.md` | Status and point 4 marked superseded by ADR-0011 |
| `adr/ADR-0005-branding-centralization.md` | Fonts: system stack until UQ-02 |
| `adr/ADR-0010-locale-strategy.md` | Marathi staged acceptance |
| `adr/ADR-0011-gst-rate-storage-and-rounding.md` | New; supersedes ADR-0008 point 4 |
| `adr/README.md` | ADR index updated |

**ADR convention preserved:** ADR-0008 point 4 was not silently rewritten. It is struck through and marked superseded, with a new accepted ADR-0011 recording the new decision.

---

## 6. Confirmation

- No application code changed in Part A.
- No database migration was written or run.
- No GST, payment, printing, or LAN/offline implementation was started.
- No dependency was added, upgraded, or audited in this phase.
- The AGPL-3.0 licence and source-offer obligations are unchanged.
