# FloCafe: merge identical items on printed bills

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/650
- **650**

## Problem / goal
On **customer bills and receipts**, print identical lines (same product, unit price, and notes) as **one row** with summed quantity and line total. **Kitchen tickets** keep original line order. **Tax and payable totals** stay based on the **unmerged** order items. An opt-in or default-on print setting is enough.

Upstream inspiration only (FloCafe). Do not copy upstream code. Body key: `upstream-watch: FreeOpenSourcePOS/FloCafe`.

## High-level instructions for coder
- Read issue #650 and current print paths: browser invoice / Factura (`docs/0017-billing-customers-factura.md`), thermal receipt jobs and Settings → Printing (`docs/0070-hardware-printing.md`), kitchen tickets (`docs/0015-kitchen-display.md`).
- Apply merge only on **guest-facing printed bills/receipts**. Identical means same product, same unit price, and same notes. Sum quantity and the line total on that printed row.
- Leave lines unmerged when product, price, or notes differ. Do **not** change stored order lines, totals, tax calculation, KDS, or kitchen print order.
- Add a tenant print setting (opt-in or default-on) under Settings → Printing, with a sensible default. Prefer config over parking. Add i18n keys for any new staff UI copy.
- Cover thermal receipt payload generation and browser bill/receipt print so both guest documents follow the same rule. Kitchen `job_type` stays unmerged.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent).
- Add or extend tests that print two identical lines plus one distinct line and assert the guest bill shows a merged row while totals and kitchen output stay unmerged.
- Keep the change small; no unrelated print layout or Factura redesign.
