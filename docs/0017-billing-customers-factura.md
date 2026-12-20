# Billing Customers (Factura)

## Overview

Restaurants often need to issue **tax invoices (Factura)** to B2B customers or anyone who requires company details on the invoice (e.g. for VAT deduction). This feature lets you:

- **Register billing customers** with company name, tax ID (CIF/NIF/VAT), address, email, and phone.
- **Search** existing customers by name, company, tax ID, or email.
- **Print an invoice (Factura)** for any order with a selected billing customer; the printed document includes a “Bill to” block with the customer’s company details.
- Optionally **link the billing customer to the order** so it is remembered for future prints.

---

## Customers page (`/customers`)

- **Access**: Open **Operations → Customers (Invoice)** in the staff sidebar (`/customers`). It is **not** under Catalog & inventory. Staff with order access (owner, admin, waiter, receptionist). Write (add/edit/delete) requires `billing_customer:write` (owner, admin, waiter).
- **List**: All billing customers for the tenant, with search by name, company name, tax ID, or email.
- **Add**: “Add customer” opens a form: Name (required), Company name, Tax ID / CIF, Address, Email, Phone, optional **Birth date** (CRM / occasions; not printed on the tax invoice).
- **Edit / Delete**: From the table; delete does not remove the link on orders that already reference the customer (order keeps the saved data).

---

## Print Factura from Orders

- **Where**: On **Orders** (`/orders`), for any order card (Pedidos Activos, Sin Pagar) or from **Historial de Pedidos** (grid: “Print Factura” column).
- **Flow**:
  1. Click **Print Factura** for an order.
  2. A modal opens with the order summary and a **Customer for invoice** dropdown (list of billing customers).
  3. Select a customer (or “None” for a receipt without company block).
  4. Click **Print invoice**. A new window opens with the invoice; if a customer was selected, a **Bill to** block shows company name, tax ID, address, and email. The browser print dialog opens.
  5. If you selected a customer, the order is updated to link that billing customer so next time it is pre-selected.
- **Identical lines (#650):** When **Settings → Printing → Merge identical items on guest bills** is on (default), the printed Factura / receipt (and emailed / customer-portal invoice HTML) groups lines with the same product, unit price, and notes into one row with summed quantity. Notes include both customization and modifiers. Tax and payable totals still use the unmerged order items. Kitchen tickets are unchanged. See `docs/0070-hardware-printing.md`.

### Email invoice (#549)

Staff can **email** the invoice HTML to a guest mailbox without opening the browser print dialog:

1. From **Orders** → **Print Factura** modal: enter or confirm **Send invoice to**, then **Email invoice**.
2. From **Waiter floor** table detail: **Email invoice** opens a modal with the same send path, plus **#562** search / guest form (below).
3. Prefill order: `order.invoice_email` → linked billing customer email → empty (staff paste/type).
4. Optional billing customer in the Factura modal still sets the “Bill to” block and can link the customer on the order.
5. Server builds HTML (same line/totals idea as print, including customization and modifier notes), sends via tenant/global SMTP (`Settings → Email`). Clear **400** if SMTP is missing; **502** if send fails.
6. Resend is allowed; UI shows an honest “already sent” hint when `order.invoice_email_sent_at` is set. Response includes `already_sent` / `previous_sent_at`.
7. When `fiscal_mode` is `test` or `live`, the send path issues (or reuses) the fiscal alta before building the email, same idea as Print Factura.

Guest display still only **stores** `order.invoice_email` (`docs/0078-customer-facing-display.md`); it does not auto-send.

### Waiter floor: search + fullscreen guest form (#562)

On `/waiter` **Email invoice**:

1. **Search** (debounced) against tenant billing customers (`GET /billing-customers?search=…`) by name, company, tax id, or email. Picking a row fills `to_email` and sets `billing_customer_id` for send.
2. Optional **Order email** chip when `order.invoice_email` is set (one tap to fill the address without creating a customer).
3. Staff can still type/paste an email only (quick B2C path; no customer create).
4. **Guest not listed? Add details** opens a **tenant-branded fullscreen** form (large inputs: name + email required; optional phone, company, tax id, address). **Done** creates a new `BillingCustomer` when the user has `billing_customer:write`, links `order.billing_customer_id`, and returns to the send dialog with values filled. Without write permission, Done only fills the email field.
5. Staff confirms **Send** (`POST /orders/{id}/invoice-email`). Cancel / Escape closes guest form or modal at every step.

---

## Backend

- **Model**: `BillingCustomer` (tenant-scoped): `name`, `company_name`, `tax_id`, `address`, `email`, `phone`, optional `birth_date` (date only).
- **Order**: Optional `billing_customer_id`; `invoice_email`; `invoice_email_sent_at` (last successful staff email send). `GET /orders` includes these plus nested `billing_customer` when set.
- **Endpoints**:
  - `GET /billing-customers?search=...` - list (with optional search).
  - `POST /billing-customers` - create.
  - `GET /billing-customers/:id` - get one.
  - `PUT /billing-customers/:id` - update.
  - `DELETE /billing-customers/:id` - delete.
  - `PUT /orders/:id/billing-customer` - set or clear `billing_customer_id` (body: `{ "billing_customer_id": number | null }`).
  - `POST /orders/:id/invoice-email` - body `{ "to_email": string, "billing_customer_id"?: number | null }`; permission `order:read`; returns `{ ok, order_id, to_email, already_sent, previous_sent_at, sent_at }`.
- **Permissions**: `billing_customer:read`, `billing_customer:write` (see `back/app/permissions.py`). Invoice email uses `order:read` (same staff who can print Factura).
- **Migration**: `back/migrations/20260316140000_add_billing_customer.sql` (creates `billing_customer` table and `order.billing_customer_id`); `back/migrations/20261206113000_order_invoice_email_sent_at.sql` (`order.invoice_email_sent_at`).

---

## i18n

- **CUSTOMERS**: title, add, edit, name, company, tax ID, address, email, phone, search placeholder, loading, none, delete confirm, Print Factura, Select customer for invoice, Bill to.
- **NAV.CUSTOMERS**: “Customers (Factura)” (or equivalent).

Locales: English, Spanish (others can be added following the same keys).

---

## End-user customer portal (#584)

Logged-in diners at **`/customer`** can request or download a tax invoice for **orders linked to their** `customer_id` when the restaurant has **`fiscal_mode`** `test` or `live`. The portal reuses the same **`FiscalInvoice`** engine and Factura HTML as staff (no second invoice system). Profile fields on end-user `Customer` (`business_name`, `tax_id`, `address`) are mapped into a tenant **`BillingCustomer`** for the “Bill to” block when the order is still fiscally mutable. If fiscal invoicing is **`off`**, the UI shows an unavailable message and APIs return **`customer_fiscal_disabled`**. Email must be verified before issue/download.

See **`docs/0018-verifactu-fiscal-invoicing.md`** for the portal API paths.

## VeriFactu preparation (Spain)

For **server-side fiscal issuance**, tenant **`fiscal_mode`**, persisted fiscal documents, and the **QR / legal text print path**, see **`docs/0018-verifactu-fiscal-invoicing.md`**.
