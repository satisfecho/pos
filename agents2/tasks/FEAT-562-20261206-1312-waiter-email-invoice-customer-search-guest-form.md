# Waiter floor email invoice: search billing customers + fullscreen guest form

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/562
- **562**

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
