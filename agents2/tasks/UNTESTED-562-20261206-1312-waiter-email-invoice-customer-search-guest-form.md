# Waiter floor email invoice: search billing customers + fullscreen guest form

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/562
- **562**

## Status
- **Implemented:** 2026-12-06 (agent 010)
- FEAT → WIP → UNTESTED

## Problem / goal
Improve the **Email invoice** dialog on `/waiter` (extends shipped #549): staff should search registered **billing customers** by name/email/tax id instead of only typing an address. If the guest is not in the database, offer a **fullscreen form** the customer can fill on the device, then continue send. Parent epic #519. Docs: `docs/0017-billing-customers-factura.md`, `docs/0078`, `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- In the existing Email invoice flow: add a debounced **search** against tenant billing customers (Factura CRM); picking a row fills `to_email` and optional `billing_customer_id`. Optionally chip `order.invoice_email` when set.
- No-match path: **Guest not listed? Add details** opens a tenant-branded **fullscreen** form (large inputs: at least name + email; optional phone, company, tax id / address). **Done** returns to the send dialog with values filled; staff confirms **Send**.
- Create/update **BillingCustomer** with existing staff permissions and link `order.billing_customer_id` when the guest form completes. Keep typed/pasted email-only send (no customer create) as a quick B2C path.
- Reuse existing billing-customer list/search APIs and `POST /orders/{id}/invoice-email`. Easy cancel at every step.
- Out of scope: marketing consent (unless a trivial optional checkbox already exists), end-user `/customer` accounts unless already linked, cross-tenant search, replacing display-only email store flows.
- i18n; update `0017` / `0116`; smoke search + guest form + send.
- Work on `development`.

## What was implemented
- Waiter floor Email invoice modal: debounced search (`GET /billing-customers?search=`), result pick → `to_email` + `billing_customer_id`, optional order-email chip, clear selection, guest-form link.
- Fullscreen tenant-branded guest form (logo + name); Done creates BillingCustomer when `billing_customer:write`, links order, returns to send dialog. Without write: fills email only.
- Escape closes guest form then modal; typed email-only send still works.
- Docs: `docs/0017-billing-customers-factura.md`, `docs/0116-waiter-floor-design.md`, `docs/testing.md`.
- Handbook: `front/public/manual-usuario/content/en.html`, `es.html`.
- i18n: `WAITER_FLOOR.EMAIL_INVOICE_*` in all locales.
- Smoke: `front/scripts/test-waiter-email-invoice.mjs` / `npm run test:waiter-email-invoice`.

## Testing instructions
1. Ensure stack is up with demo data (at least one table with an open order). App on HAProxy port (e.g. `http://127.0.0.1:14202` or `4202`).
2. Run: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-email-invoice.mjs` (or `npm run test:waiter-email-invoice --prefix front`). Expect **PASS** for search no-match, guest form Done filling email + selected customer, and send attempt (SMTP may soft-fail and leave modal open).
3. Manual spot-check on `/waiter`: open Email invoice → type a known customer name → pick row → confirm email filled → Send (SMTP configured) or Cancel.
4. Open **Guest not listed? Add details** → verify large branded form → Cancel returns to modal without create; Done with name+email creates customer and links.
5. Confirm docs describe the new UX: `docs/0017-billing-customers-factura.md` (section Waiter floor search + guest form), `docs/0116-waiter-floor-design.md` (#562 shipped), handbook EN/ES Waiter floor bullet for Email invoice.
6. Optional: `python3 scripts/check-i18n-locale-parity.py` (known pre-existing `ar` gaps outside this change are OK if new `WAITER_FLOOR.EMAIL_INVOICE_*` keys exist in all locales).

### Docs / handbook paths to gate
- `docs/0017-billing-customers-factura.md`
- `docs/0116-waiter-floor-design.md`
- `docs/testing.md`
- `front/public/manual-usuario/content/en.html`
- `front/public/manual-usuario/content/es.html`
- `CHANGELOG.md` `[Unreleased]`
