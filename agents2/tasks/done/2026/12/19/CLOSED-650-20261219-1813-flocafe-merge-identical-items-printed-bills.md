---
## Closing summary (TOP)

- **What happened:** Issue #650 asked that identical guest-bill lines print as one summed row while kitchen tickets and payable totals stay on the original order lines.
- **What was done:** Tenant setting `receipt_merge_identical_items` (default on) merges identical lines on thermal receipts, Factura/guest bill print, invoice email, and the customer portal invoice; kitchen jobs stay unmerged; stored lines and totals unchanged (`87842ba22`).
- **What was tested:** Tester PASS — migration `20261219182000`, pytest, Settings → Printing toggle, live order #1497 merge vs kitchen, setting off, smoke and docs/handbook gate.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-19 18:31
---

# FloCafe: merge identical items on printed bills

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/650
- **650**

## Status
- **CLOSED** - guest-bill merge of identical printed lines verified (#650).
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

## Test report

1. **Date/time (UTC):** 2026-12-19 18:22–18:30 UTC. Log window: `docker logs --since 25m` on `pos-front` / `pos-back` covering that interval.
2. **Environment:** amvara3 Docker (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`), `BASE_URL=http://127.0.0.1:14202`, branch `development` (`87842ba22`). Host has Chromium; Puppeteer ran in `ghcr.io/puppeteer/puppeteer:latest` because host Node is absent.
3. **What was tested:** migration `20261219182000`; pytest merge + print jobs; Settings → Printing default/toggle; live order with two identical Pozole lines plus Chile Relleno; Factura/receipt merge vs kitchen unmerged; setting off reprint; smoke `test:settings-printing-docs`; docs/handbook gate; contrast on the new Printing checkbox.
4. **Results:**
   - Migration **PASS** — `python -m app.migrate --check` reports schema `20261219182000` applied / DB up to date.
   - Backend pytest **PASS** — `18 passed, 1 skipped` for `test_print_merge_identical.py` and `test_print_jobs.py`.
   - Staff UI default + save **PASS** — `[data-testid="receipt-merge-identical-items"]` checked; label “Merge identical items on guest bills”; toggle off/on persisted via `PUT /tenant/settings`.
   - Guest bill merge **PASS** — live order `#1497` stored 3 lines (Pozole, Chile Relleno, Pozole), total `5100`. Thermal receipt payload `2x Pozole` + `1x Chile Relleno`, total `51.00`. Browser Print Factura rows: Pozole qty 2, Chile Relleno qty 1, total €51.00. Order card still listed two Pozole lines.
   - Kitchen unmerged **PASS** — kitchen job kept two `1x Pozole` lines; browser kitchen ticket rows `1× Pozole`, `1× Chile Relleno`, `1× Pozole`.
   - Setting off **PASS** — receipt and Factura listed each original line; totals stayed `51.00`. Setting restored **on**.
   - Smoke **PASS** — docs link `docs/0070-hardware-printing.md` OK; merge checkbox present and checked.
   - Docs/handbook **PASS** — section **Merge identical items on guest bills (#650)**; Factura identical-lines note; EN/ES Settings paragraphs mention the Printing merge option. No Printing screenshot recapture required.
   - Contrast **PASS** — checkbox label ~16.6:1 and hint ~4.5:1 on Settings background.
5. **Overall:** **PASS**
6. **Delivery:** **complete**
7. **Product owner feedback:** Guest bills now print identical items as one summed row while kitchen tickets and payable totals stay on the original order lines. Staff can leave the Printing option on (default) or turn it off to restore one-line-per-item bills. The live demo check matched the intended restaurant receipt layout.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
   3. `http://127.0.0.1:14202/login?tenant=1`
   4. `http://127.0.0.1:14202/settings`
   5. `http://127.0.0.1:14202/staff/orders?focusOrder=1497`
   6. `http://127.0.0.1:14202/staff/orders?table=7`
   7. Factura print popup (`about:blank`, title VF-17) for order 1497
   8. Kitchen print popup (`about:blank`, title Kitchen #1497)
9. **Relevant log excerpts:**
   - migrate: `Database is up to date (version 20261219182000)`
   - pytest: `18 passed, 1 skipped, 2 warnings in 8.61s`
   - smoke: `Merge checkbox present, checked= true` / `Settings Printing docs link smoke passed.`
   - back: `PUT /tenant/settings` `200`; `POST /print-jobs` used during live receipt/kitchen checks
   - front: no `Application bundle generation failed` / `ERROR TS` in the log window (existing NG8113 unused-translate warnings only)
   - app: `GET /` 200, `GET /api/health` 200
