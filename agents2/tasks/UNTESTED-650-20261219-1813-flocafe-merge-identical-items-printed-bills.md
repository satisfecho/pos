# FloCafe: merge identical items on printed bills

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/650
- **650**

## Status
- **UNTESTED** - guest-bill merge of identical printed lines shipped (#650).
- Default: **on** (`receipt_merge_identical_items`). Kitchen tickets stay unmerged.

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

## What was implemented
- Tenant setting `receipt_merge_identical_items` (default **true**). Settings → Printing checkbox. Migration `back/migrations/20261219182000_tenant_receipt_merge_identical_items.sql`.
- Thermal **receipt** jobs merge identical lines (same product, unit price, notes) and sum quantity. Kitchen `job_type` stays unmerged. Payable `total_cents` still uses unmerged order items.
- Browser Factura / guest bill print merges the same way. Invoice email HTML and customer portal invoice reuse that server HTML.
- Stored order lines are unchanged. GET `/orders` items now include `product_id` so the browser merge can key on product.
- Docs: `docs/0070-hardware-printing.md`, `docs/0017-billing-customers-factura.md`. Handbook: `front/public/manual-usuario/content/en.html` and `es.html`. No existing Settings Printing screenshot to recapture.

## Testing instructions
1. Apply migration if needed: `docker compose exec back python -m app.migrate` then `--check` (expect `20261219182000`).
2. Backend: `docker compose exec -T back python3 -m pytest /app/tests/test_print_merge_identical.py /app/tests/test_print_jobs.py -q`. Expect PASS: two identical Burger lines plus Salad print as `2x Burger` + `1x Salad` on the receipt; kitchen still has two `1x Burger` lines; total stays `32.00`; setting off keeps three receipt lines.
3. Staff UI: log in, open **Settings → Printing**. Confirm **Merge identical items on guest bills** is checked by default (`data-testid="receipt-merge-identical-items"`). Toggle off/on and confirm it saves.
4. Create or open an order with two identical lines (same product, price, notes) and one different line. **Print Factura** / receipt: guest bill shows one merged row with summed qty. Kitchen ticket keeps original lines. Order totals unchanged.
5. Turn the setting off and reprint: guest bill lists each original line.
6. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:settings-printing-docs --prefix front` (or Puppeteer image + Chromium). Expect docs link OK and merge checkbox present.
7. Docs/handbook gate: `docs/0070-hardware-printing.md` section **Merge identical items on guest bills (#650)**; `docs/0017-billing-customers-factura.md` Print Factura notes; handbook EN/ES Settings paragraphs mention the Printing merge option. Paths:
   - `docs/0070-hardware-printing.md`
   - `docs/0017-billing-customers-factura.md`
   - `front/public/manual-usuario/content/en.html`
   - `front/public/manual-usuario/content/es.html`

**Delivery:** complete
