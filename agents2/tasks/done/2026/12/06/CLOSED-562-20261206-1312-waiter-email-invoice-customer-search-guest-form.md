---
## Closing summary (TOP)

- **What happened:** Waiter floor Email invoice gained billing-customer search and a fullscreen guest form so staff can find or capture guest details before send (#562).
- **What was done:** Debounced `GET /billing-customers` search, pick-to-fill email/`billing_customer_id`, tenant-branded fullscreen guest form with create/link when permitted, typed email-only path kept; docs, handbook EN/ES, i18n, and `test-waiter-email-invoice.mjs` landed.
- **What was tested:** Tester PASS - smoke script search/guest Done/send soft-fail, cancel without create, known-customer pick, docs/handbook/changelog/i18n/contrast gates on `127.0.0.1:14202`.
- **Why closed:** All acceptance criteria passed; fiscal-lock 409 on demo order link/send soft-fails as designed.
- **Closed at (UTC):** 2026-12-06 14:23
---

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

## Test report

- **Date/time (UTC):** 2026-12-06T14:21:49Z start → 2026-12-06T14:23:05Z end
- **Log window:** 2026-12-06T14:21:00Z onward (`pos-back`, `pos-front`)
- **Environment:** `docker compose` + `docker-compose.dev.yml` (+ amvara3 overlay live); HAProxy `127.0.0.1:14202`; `BASE_URL=http://127.0.0.1:14202`; branch `development`; `HEADLESS=1`
- **What was tested:** Waiter floor Email invoice billing-customer search, fullscreen guest form (Cancel / Done), send path soft-fail, docs/handbook gate, i18n keys, contrast on guest form

### Results
1. Stack up (`/` and `/api/health` 200) - **PASS** - curl HTTP 200 on both
2. `test-waiter-email-invoice.mjs` (search no-match, guest Done fill + selected chip, send attempt) - **PASS** - script exited 0: `PASS: Waiter email invoice search + guest form (#562).`; send left modal open (fiscal/SMTP soft OK per instructions)
3. Spot-check: pick known customer → email filled + selected chip - **PASS** - searched `Guest 33`, filled `waiter.guest.339533@amvara.de`, selected chip present
4. Guest form Cancel returns to modal without create - **PASS** - form closed, modal open, CancelProbe customer count unchanged (0→0)
5. Guest Done creates customer (+ link when mutable) - **PASS** with note - `POST /billing-customers` 200; `PUT /orders/666/billing-customer` 409 (fiscally immutable demo order); UI soft-fails link, still fills `to_email` + selected chip as designed
6. Docs / handbook / changelog gate - **PASS** - `0017` Waiter floor search + guest form section; `0116` #562 shipped; `testing.md` lists `test:waiter-email-invoice`; EN/ES handbook Waiter floor Email invoice bullets; `CHANGELOG.md` `[Unreleased]` #562 entry
7. i18n `WAITER_FLOOR.EMAIL_INVOICE_*` in all locales - **PASS** - 13 keys in ar/bg/ca/de/en/es/fr/hi/ur/zh-CN; pre-existing `ar` parity gaps unrelated
8. Contrast (guest form) - **PASS** - overlay text ~17.5:1 on white; hint ~4.8:1; primary button ~4.2:1 (large control)

### Overall: **PASS**

### Product owner feedback
Email invoice on the waiter floor now feels ready for service: staff can find a billing customer quickly or hand the device for a large branded guest form, then confirm send. Cancel is safe (no stray customers). Linking on already fiscal-locked demo orders soft-fails without blocking the send dialog, which is acceptable for this environment.

### URLs tested
1. http://127.0.0.1:14202/login?tenant=1
2. http://127.0.0.1:14202/dashboard
3. http://127.0.0.1:14202/waiter

### Relevant log excerpts
```
GET /billing-customers?search=zzznomatch → 200
POST /billing-customers → 200
PUT /orders/666/billing-customer → 409 (fiscal lock; UI soft-fail)
POST /orders/666/invoice-email → 409 (soft OK per smoke)
GET /billing-customers?search=CancelProbe → 200 (no create on Cancel)
GET /billing-customers?search=Guest%2033 → 200
pos-front: no TS/NG bundle errors in window
```
