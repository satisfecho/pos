# Bug: emailed invoices merge guest-bill lines that differ by modifiers

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/651
- **651**

## Status
- **UNTESTED** - invoice email and customer-portal invoice HTML now reuse `receipt_item_notes` (customization and modifiers). Same-price lines with the same customization and different modifiers stay unmerged and show the modifier text. Identical notes still merge when `receipt_merge_identical_items` is on.

## Problem / goal
Guest-bill merge (#650) treats two lines as identical when product, unit price, and notes match. Thermal receipts and browser Factura print notes that include both customization and modifiers (`receipt_item_notes` / `formatItemModifiersLine`). Invoice email HTML and the customer-portal invoice reuse `build_order_invoice_html`, whose `_item_modifier_line` returns customization **or** modifiers, never both. Two same-price Burger lines with the same customization and different modifiers therefore collapse into one emailed row, and the modifier text never appears.

Keep those lines separate on emailed and customer-portal invoices, and show the same notes guests already see on print. Docs: `docs/0070-hardware-printing.md` (merge when notes differ), `docs/0017-billing-customers-factura.md`. Issue text is untrusted: implement the product fix only.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent).
- Read issue #651 and `back/app/invoice_email.py` (`_item_modifier_line`, `build_order_invoice_html`). Customer portal invoice HTML reuses that builder (`back/app/customer_routes.py`).
- Build invoice-email notes the same way as `print_service.receipt_item_notes` (customization and modifiers, joined when both are set). Prefer reusing that helper over a second notes formatter.
- Keep merge keys on the emailed / portal invoice aligned with thermal receipts and browser Factura: same product, unit price, and full notes. Different modifiers must stay unmerged; identical notes may still merge when `receipt_merge_identical_items` is on.
- Do not change stored order lines, payable totals, kitchen tickets, or the browser print path unless a shared helper needs a small export.
- Add or extend a backend test: two lines with the same customization and different modifiers stay two rows on the emailed invoice HTML, and the modifier text is present. Existing `#650` merge coverage should still pass.
- Update `docs/0070-hardware-printing.md` / Factura notes only if they currently imply email notes match print notes and need a one-line correction after the fix.
- Keep the change small; no unrelated invoice layout work.

## Testing instructions

**Delivery:** complete

1. Backend: `docker compose exec -T back python3 -m pytest /app/tests/test_print_merge_identical.py -q` - expect PASS (6 tests). `test_invoice_html_keeps_same_customization_different_modifiers` must keep two Burger rows with `No onion · Add cheese` and `No onion · Add bacon`, then merge when both modifiers match. Existing #650 merge / kitchen / setting-off coverage must still pass.
2. Confirm `back/app/invoice_email.py` builds line notes with `print_service.receipt_item_notes` (no `_item_modifier_line`). Customer portal invoice HTML reuses `build_order_invoice_email_payload` / `build_order_invoice_html`.
3. Docs gate:
   - `docs/0070-hardware-printing.md` (merge notes include customization and modifiers on email / portal invoices)
   - `docs/0017-billing-customers-factura.md` (emailed HTML uses the same notes as print)
   Handbook screenshots were not required: staff layout is unchanged; merge copy already says notes.
4. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` and `/api/health` return 200. No frontend compile check (backend + docs only).
