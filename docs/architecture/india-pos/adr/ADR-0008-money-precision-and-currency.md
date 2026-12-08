# ADR-0008 - Money precision and currency

**Status:** Accepted for Phase 1; point 4 superseded by ADR-0011 (GST rate storage and rounding)
**Date:** 2026-12-08
**Related:** `DATA_MODEL_DESIGN.md`, `INDIA_GST_ARCHITECTURE.md`, `adr/ADR-0011-gst-rate-storage-and-rounding.md`

## Context

The codebase stores money as integer minor units in columns named `*_cents`, and `Tenant.currency_code` already accepts ISO-4217 values including `INR`. India uses the rupee and paise, with non-trivial formatting (Indian digit grouping) and tax rates with fractional components.

## Decision

1. Store all money as integer paise. Keep the existing `*_cents` column names.
2. Do not rename columns to `*_paise`. The rename touches hundreds of call sites for cosmetic gain and increases merge conflicts.
3. Do not use floating point or `Decimal` for money in application calculations.
4. ~~Use `numeric` only for tax rate percentages, which are not money.~~ Superseded by ADR-0011: GST rates are stored as integer basis points, not percentages.
5. Format money at the presentation edge through one locale-aware service using `en-IN`, `hi-IN`, or `mr-IN`.
6. Enforce `INR` for India mode at provider and document boundaries.
7. Round deterministically: per line for tax extraction, once per document for rupee round-off.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Rename to paise | Cosmetic, huge diff, no behavior change |
| Decimal money | Mixes with existing integer columns, needs conversion at every boundary |
| Float | Rounding errors in financial records |
| Store rupees as integers | Loses paise precision, invalid for GST amounts |

## Consequences

Positive:

- No change to existing financial code.
- Exact arithmetic.
- Simple provider integration because Razorpay also uses paise.

Negative:

- Column names are semantically imprecise for INR.
- Developers must remember the unit.

## Enforcement

- Tests assert no float arithmetic in money paths.
- Documented rounding rules with worked examples.
- A lint or review checklist item for new money columns.
