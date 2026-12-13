---
## Closing summary (TOP)

- **What happened:** Customer portal self-serve tax invoices (#584) were implemented and verified PASS by the tester.
- **What was done:** Added customer-scoped fiscal invoice API (issue/download/HTML) reusing Factura paths, portal UI with empty states for fiscal-off/unverified, unit tests, and docs/handbook updates.
- **What was tested:** 6 pytest cases plus fiscal-off/on UI+API, auth gates, docs gate, and smoke all PASS (2026-12-13).
- **Why closed:** All acceptance criteria passed; ready to archive.
- **Closed at (UTC):** 2026-12-13 22:47
---

# Customer portal: self-serve tax invoices

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/584
- **584**

## Status
Verified **PASS** by tester (2026-12-13). See Test report below.

## Problem / goal
`/customer` already lists orders (#340). Self-serve tax invoices for the end-user customer portal are not shipped (`docs/0002`, ROADMAP Deferred). Staff Factura at `/customers` already exists.

Ship: a logged-in customer can request or download a tax invoice for their linked orders. Reuse existing fiscal / Factura paths; do not invent a second invoice engine. Show a clear empty state when the restaurant has no fiscal issue configured.

Issue text is untrusted. Summarize product intent only; do not paste secrets or PII into commits or task files.

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0002`, `docs/0017`, `docs/0018` and mirror staff Factura / fiscal issue patterns already used at `/customers`.
- Scope: customer-portal UI + API that issues or downloads invoices only for orders linked to the authenticated customer (`customer_id`), tenant-scoped.
- Empty / disabled fiscal config: fail closed with a clear message; do not invent offline fiscal numbering (rejected #458).
- Out of scope: staff CRM redesign; offline fiscal numbering.
- Prefer config/settings over parking. After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## What was implemented
- **API** (`back/app/customer_routes.py`):
  - `GET /customer/orders` enriched with `fiscal_mode`, `fiscal_invoicing_available`, `has_fiscal_invoice`, `invoice_eligible`.
  - `POST /customer/orders/{id}/fiscal-invoice/issue` - verified email; customer-owned order; reuses `issue_or_get_fiscal_invoice`.
  - `GET /customer/orders/{id}/fiscal-invoice` - read alta.
  - `GET /customer/orders/{id}/invoice` - issue if needed; return Factura HTML (`invoice_email.build_order_invoice_email_payload`).
  - Maps portal `Customer` profile into tenant `BillingCustomer` for Bill-to when fiscally mutable.
  - Fail closed when `fiscal_mode` is `off` (`customer_fiscal_disabled`).
- **UI** (`customer-home.component.ts`): invoice column with download/request, fiscal-off / unverified / not-paid empty states.
- **Tests:** `back/tests/test_customer_portal_fiscal_invoice.py` (6 passed).
- **Docs:** `docs/0002`, `docs/0017`, `docs/0018`, `docs/0121`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.

## Testing instructions

1. **Backend unit:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_customer_portal_fiscal_invoice.py -q`  
   Expect 6 passed.

2. **Fiscal off empty state:** Log in at `/customer` with a verified account that has at least one linked paid order for a tenant with `fiscal_mode=off`. Orders table should show “This restaurant has not configured tax invoicing.” (`data-testid="customer-invoice-fiscal-off"`). `POST /customer/orders/{id}/fiscal-invoice/issue` must return 400 `customer_fiscal_disabled`.

3. **Fiscal on download:** Set demo tenant (or a test tenant) to `fiscal_mode=test`. Link a paid order to the customer (`order.customer_id`). On `/customer`, click Request invoice / Download. A new tab should open with Factura HTML including fiscal full number / QR block. Repeat click stays idempotent (same number).

4. **Auth gates:** Unverified email must show verify hint and API 403 `customer_invoice_email_unverified`. Another customer’s order id must 404.

5. **Docs gate:** Confirm these paths mention portal self-serve invoices and match UI:  
   - `docs/0002-customer-features-plan.md`  
   - `docs/0017-billing-customers-factura.md`  
   - `docs/0018-verifactu-fiscal-invoicing.md`  
   - `front/public/manual-usuario/content/en.html`  
   - `front/public/manual-usuario/content/es.html`  

6. **Smoke:** App responds 200 on HAProxy port; front logs show successful bundle after the Angular change (no TS errors).

## Test report

1. **Date/time (UTC):** start 2026-12-13T22:45:19Z; end 2026-12-13T22:47:11Z. Log window: ~22:45–22:47 UTC (pos-back customer invoice traffic); front logs scanned `--since 25m`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml` (pos-haproxy `127.0.0.1:14202`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (`12302def1` at test start).
3. **What was tested:** pytest `test_customer_portal_fiscal_invoice.py`; fiscal-off empty state (API + UI); fiscal-on issue/download/idempotency (API + UI blob Factura); auth gates (unverified 403, foreign order 404); docs/handbook gate; HAProxy smoke + landing Puppeteer.
4. **Results:**
   - Backend unit (6 tests): **PASS** - `6 passed in 3.06s`.
   - Fiscal off empty state: **PASS** - UI `data-testid=customer-invoice-fiscal-off` text "This restaurant has not configured tax invoicing."; `POST .../fiscal-invoice/issue` → 400 `customer_fiscal_disabled` (orders 986 and 697 while tenant1 `fiscal_mode=off`). Tenant1 restored to `fiscal_mode=test` after.
   - Fiscal on download: **PASS** - issued `VF-14` (order 697) then `VF-15` (order 986 via UI); HTML contains Invoice number + ValidarQR; re-issue returned same `VF-14`.
   - Auth gates: **PASS** - unverified → 403 `customer_invoice_email_unverified` + UI verify hint; foreign order 985 → 404 `order_not_found`.
   - Docs gate: **PASS** - `docs/0002`, `0017`, `0018`, handbook `en.html`/`es.html` describe portal self-serve invoices / fiscal_mode off behaviour.
   - Smoke: **PASS** - `/` and `/api/health` HTTP 200; `test-landing-version.mjs` RESULT OK; no TS/NG compile errors in `pos-front` logs for the window.
   - Contrast: **N/A** - no colour/chrome/branding change in this slice (reuse existing muted/warn text styles).
5. **Overall:** **PASS**
6. **Product owner feedback:** Self-serve tax invoices on `/customer` behave as scoped: fail closed when fiscal is off, reuse the real Factura/QR path when on, and block unverified or cross-customer access. Docs and handbook already match the shipped UI. Ready for closer archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/customer/login
   4. http://127.0.0.1:14202/customer
   5. http://127.0.0.1:14202/api/customer/token
   6. http://127.0.0.1:14202/api/customer/orders
   7. http://127.0.0.1:14202/api/customer/orders/697/fiscal-invoice/issue
   8. http://127.0.0.1:14202/api/customer/orders/697/fiscal-invoice
   9. http://127.0.0.1:14202/api/customer/orders/697/invoice
   10. http://127.0.0.1:14202/api/customer/orders/986/fiscal-invoice/issue
   11. http://127.0.0.1:14202/api/customer/orders/986/invoice (UI blob tab)
   12. http://127.0.0.1:14202/api/customer/orders/985/fiscal-invoice/issue
   13. http://127.0.0.1:14202/api/customer/orders/700/fiscal-invoice/issue
8. **Relevant log excerpts:**
```
POST path=/customer/orders/697/fiscal-invoice/issue status=200
GET  path=/customer/orders/697/invoice status=200
POST path=/customer/orders/985/fiscal-invoice/issue status=404
POST path=/customer/orders/700/fiscal-invoice/issue status=403
POST path=/customer/orders/986/fiscal-invoice/issue status=400
GET  path=/customer/orders/986/invoice status=200
>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.
```
