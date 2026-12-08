# ADR-0002 - India GST domain boundary

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `INDIA_GST_ARCHITECTURE.md`, `DATA_MODEL_DESIGN.md`

## Context

The existing `Tax` model stores one integer `rate_percent` per row with validity dates. India GST needs CGST, SGST, IGST, and cess as separate amounts, HSN or SAC classification, place of supply, financial-year series, credit notes, and immutable historical snapshots. Existing consumers, including the VeriFactu invoice builder, assume a single rate and silently default a missing rate to 21 percent, a Spanish standard.

Options:

1. Extend `Tax` with component columns.
2. Replace `Tax` with a new model.
3. Supplement `Tax` with a dedicated India domain and leave legacy behavior intact.

## Decision

Adopt option 3. Create a separate India GST domain:

- `gst_registration`, `gst_rate`, `gst_rate_component`, `product_gst_profile`
- `gst_document`, `gst_document_line`, `gst_series`
- Additive snapshot columns on `order_item` and `order`

`Tax` and `FiscalInvoice` remain unchanged and are not used for new India orders. A per-tenant flag selects the mode, and mode changes are audited and only allowed at a period boundary.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Extend `Tax` with four component columns | Breaks the meaning of `rate_percent` for every existing consumer; forces country-specific branching inside Spanish fiscal code; risks wrong invoices |
| Replace `Tax` everywhere | Large blast radius, breaks Spain and every report, high merge conflict with upstream |
| Store GST only as a JSON blob on the order | No queryable rate-wise or HSN reporting, no referential integrity, hard to audit |
| Compute GST at report time only | Legal documents must be immutable; retroactive rate changes would rewrite history |

## Consequences

Positive:

- Existing installs and tests are untouched.
- India requirements are expressible without compromise.
- Documents can be immutable and self-contained.
- Upstream merges stay tractable.

Negative:

- Two tax concepts coexist, which must be documented and enforced by a mode flag.
- Some duplication in reporting code.
- Migration and backfill work for a tenant switching modes.

## Enforcement

- India mode raises an error when a product has no GST profile; it never falls back to 21 percent.
- The mode flag is owner-only and audited.
- Tests assert that Spain mode still produces identical results.
