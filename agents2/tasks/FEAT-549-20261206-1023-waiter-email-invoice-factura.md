# Waiter-fast: email customer invoice/Factura to guest mailbox in one tap

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/549
- **549**

## Problem / goal
Staff can print Factura and guests can store `order.invoice_email`, but there is **no** staff path to **email** the invoice PDF/HTML to the guest mailbox. Add a **one-tap / few-tap** Email invoice action from Orders (and ideally Waiter floor table detail / post-pay): pre-fill email from `order.invoice_email` then linked billing customer email, confirm, send via tenant SMTP with clear success/fail toast.

Docs: `docs/0017-billing-customers-factura.md`, `docs/0018-verifactu-fiscal-invoicing.md`, `docs/0078-customer-facing-display.md` (stored email only today). Related: print path #529; waiter speed #547 / #548.

Out of scope for v1: replacing VeriFactu rules; marketing mail; guest self-serve email portal.

## High-level instructions for coder
- Work on **`development`**; sync before editing.
- Add a staff **Email invoice** action (Orders; prefer also waiter floor table detail when an order is in scope).
- Prefill: `order.invoice_email` → billing customer email → empty input; optional short billing-customer pick only when company block is needed; keep B2C path short.
- Backend: e.g. `POST /orders/{id}/invoice-email` with `{ to_email, billing_customer_id? }`; reuse print invoice HTML/PDF; send with existing tenant mail stack; clear error if SMTP missing; allow resend with an honest already-sent hint.
- Permissions: same staff who can print Factura / `order:read` (+ write if linking customer). Log send metadata without dumping PII or secrets.
- Update docs `0017` and `0078`; add smoke or API test using real test inbox / `TEST_EMAIL` (never `@example.com`).
- Do not invent credentials or paste secrets from the issue into the repo.
