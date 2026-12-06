# Waiter-fast: email customer invoice/Factura to guest mailbox in one tap

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/549
- **549**

## Status
Implemented on `development`. Ready for tester.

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

## Implementation notes
- Backend: `back/app/invoice_email.py` builds HTML/text; `POST /orders/{id}/invoice-email` in `main.py`; migration `invoice_email_sent_at`; pytest `tests/test_order_invoice_email.py` (SMTP mocked).
- Frontend: Factura modal on Orders adds email field + **Email invoice**; Waiter floor table detail has the same action in a compact modal.
- Docs: `0017`, `0078`; CHANGELOG Unreleased; i18n `ORDERS.EMAIL_INVOICE*`.

## Testing instructions

1. Ensure tenant SMTP is configured (Settings → Email) or global SMTP in `config.env`.
2. API (optional): with a staff bearer token and a real order id,
   `POST /api/orders/{id}/invoice-email` JSON `{"to_email":"<TEST_EMAIL or ralf.roeber@amvara.de>"}` → 200 `ok`; missing SMTP → 400; bad email → 422.
3. Backend unit: `docker compose exec back python -m pytest tests/test_order_invoice_email.py -q` (expects 6 passed).
4. UI Orders: open `/staff/orders` → Print Factura on an order → confirm **Send invoice to** prefills from `invoice_email` / billing customer → **Email invoice** → success toast; with SMTP unset, expect clear SMTP error toast.
5. UI Waiter: `/waiter` → select table with an order → **Email invoice** → send → toast.
6. Resend: send again on the same order → success toast mentions already sent / resent; hint visible when `invoice_email_sent_at` is set.
7. Confirm guest display still only stores email (no auto-send): `docs/0078`.
8. Front build: no Angular errors in `docker logs --since 10m pos-front`.
