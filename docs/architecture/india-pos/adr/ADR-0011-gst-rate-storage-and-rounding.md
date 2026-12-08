# ADR-0011 - GST rate storage and rounding

**Status:** Accepted for Phase 1.1. Supersedes ADR-0008 point 4.
**Date:** 2026-12-09
**Related:** `INDIA_GST_ARCHITECTURE.md`, `DATA_MODEL_DESIGN.md`, `adr/ADR-0008-money-precision-and-currency.md`, `adr/ADR-0002-gst-domain-boundary.md`

## Context

Phase 1 stored GST rates as `numeric(7,4)` percentages in `gst_rate_component.rate_percent` and stated the inclusive extraction formula as `round(gross * 100 / (100 + total_rate))` while calling `total_rate` "basis points". The units disagreed: the formula divides by 100, which is correct for a percentage, not for basis points. The worked examples used the basis-point form (`* 10000 / 11800`). Two developers following the document could produce different tax amounts on the same bill.

A percentage column also permits values that cannot be represented exactly in integer paise, which forces an unrecorded rounding decision at the storage boundary.

## Decision

1. The canonical GST rate unit is **integer basis points**, where `1 bp = 0.01 percentage point` and `10000 bp = 100 percent`.
2. `gst_rate_component.rate_bp` is `integer`. A percentage is derived for display as `rate_bp / 100`.
3. `gst_document_line` snapshots `cgst_rate_bp`, `sgst_rate_bp`, `igst_rate_bp`, `cess_rate_bp`, and `total_rate_bp`.
4. Inclusive extraction is `taxable_value = round_half_away(net * 10000, 10000 + total_rate_bp)`.
5. Rounding is **half away from zero on the magnitude**. Credit notes compute on `abs(amount)` and reapply the sign, so a credit mirrors the original exactly.
6. Cess is computed first on taxable value; the remaining tax is split, with CGST taking the floor and SGST the remainder.
7. Money remains integer paise. No float and no `Decimal` in money arithmetic.
8. A percentage accepted at an input boundary is converted once, and rejected if it is not an exact number of basis points.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep `numeric(7,4)` percent and fix only the formula | Leaves a fractional rate that cannot be represented in integer paise; conversion bug stays possible |
| Store rates as decimal strings | No arithmetic, no validation, still needs conversion |
| Python `round()` (half to even) | Inconsistent tie handling; a credit of `-X` can differ from the invoice for `+X` |
| Round each component independently | Sum drifts from the document total |

## Consequences

Positive:

- One unit in storage and calculation; no conversion in the money path.
- Every legal Indian rate is exact: 0.25 percent = 25 bp, 2.5 percent = 250 bp.
- Deterministic ties, and credit notes that reverse invoices exactly.

Negative:

- Display code must divide by 100; that is the only conversion, at the edge.
- Existing Phase 1 text and the data model had to be corrected; recorded here rather than silently rewritten.

## Enforcement

- Unit tests for exact, non-exact, tie, negative, cess, and multi-line cases.
- An invariant check that `taxable + components + round_off == total` before insert.
- A review checklist item: no percentage or float in a GST calculation path.
