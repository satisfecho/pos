---
## Closing summary (TOP)

- **What happened:** Staff needed a one-tap path to email Factura/invoice to the guest mailbox from Orders and Waiter; the first live send path crashed with DetachedInstanceError on Tenant SMTP after commit.
- **What was done:** Added POST /orders/{id}/invoice-email, Orders/Waiter Email invoice UI, docs, and a SMTP config snapshot before send so commit/expunge no longer detaches Tenant during mail delivery.
- **What was tested:** Re-test PASS - pytest 7/7 (incl. commit-then-send regression), live API 422/200/already_sent, Orders and Waiter success toasts, no DetachedInstanceError in back logs.
- **Why closed:** All pass/fail criteria met after the SMTP snapshot fix.
- **Closed at (UTC):** 2026-12-06 14:02
---

# Waiter-fast: email customer invoice/Factura to guest mailbox in one tap

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/549
- **549**

## Status
Coder fix ready for re-test (2026-12-06T13:58:45Z): DetachedInstanceError on Tenant SMTP after commit/expunge resolved via plain `smtp_cfg` snapshot before send. Live `POST /orders/666/invoice-email` → 200; resend `already_sent=true`. Pytest 7 passed.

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
- **Fix (2026-12-06):** After `session.commit()`, do not pass an expired/expunged `Tenant` into `send_email`. Capture `email_svc.snapshot_smtp_config(tenant)` while attached, commit order mutations, then `send_order_invoice_email(..., tenant=None, smtp_cfg=smtp_cfg)`. Public helper `snapshot_smtp_config` in `email_service.py`. Regression test mocks only `_aiosmtp_send` so the real commit→send path runs.

## Testing instructions

1. Ensure tenant SMTP is configured (Settings → Email) or global SMTP in `config.env`.
2. API: with staff cookie/bearer and a real order id,
   `POST /api/orders/{id}/invoice-email` JSON `{"to_email":"<TEST_EMAIL or ralf.roeber@amvara.de>"}` → **200** `ok` (must not 500 / DetachedInstanceError); missing SMTP → 400; bad email → 422.
3. Backend unit: `docker compose exec back python -m pytest tests/test_order_invoice_email.py -q` (expects **7** passed, including `test_send_survives_session_commit_without_detached_tenant`).
4. UI Orders: open `/staff/orders` → Print Factura on an order → confirm **Send invoice to** prefills from `invoice_email` / billing customer → **Email invoice** → success toast; with SMTP unset, expect clear SMTP error toast.
5. UI Waiter: `/waiter` → select table with an order → **Email invoice** → send → toast. Optional: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-email-invoice.mjs`.
6. Resend: send again on the same order → success toast mentions already sent / resent; response `already_sent: true` and `previous_sent_at` set; hint visible when `invoice_email_sent_at` is set.
7. Confirm guest display still only stores email (no auto-send): `docs/0078`.
8. Front build: no Angular errors in `docker logs --since 10m pos-front`.
9. Logs: `docker logs --since 10m pos-back` must show no `DetachedInstanceError` on invoice-email; expect `Invoice email sent order_id=...`.

## Pass/fail criteria
- Valid send returns 200 (not 500); resend returns `already_sent: true`.
- Pytest suite 7 passed including the non-mocked `_aiosmtp_send` regression.
- Orders / Waiter UI show success toast on send when SMTP works.
- No DetachedInstanceError in back logs for this path.

## Test report

- **Date/time (UTC):** 2026-12-06T13:48:30Z start → 2026-12-06T13:50:59Z end
- **Log window:** ~2026-12-06 13:48-13:51 UTC (`docker logs --since 20m pos-back` / `pos-front`)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** API `POST /orders/{id}/invoice-email` (valid + invalid email), pytest `tests/test_order_invoice_email.py`, Orders Print Factura → Email invoice UI, Waiter floor Email invoice smoke (`test-waiter-email-invoice.mjs`), docs `0017`/`0078`, front build logs, resend path (blocked by send failure)

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| 1. SMTP configured / stack up | PASS | App health 200; SMTP gate passed (`smtp_credentials_configured`) before send (not a missing-SMTP 400) |
| 2. API bad email → 422 | PASS | `POST /api/orders/666/invoice-email` `{"to_email":"not-an-email"}` → **422** `Invalid email address` |
| 2. API valid send → 200 ok | **FAIL** | `POST /api/orders/666` and `/253` and UI order **483** → **500** Internal Server Error |
| 3. Pytest suite (6 passed) | PASS | `docker compose exec back python -m pytest tests/test_order_invoice_email.py -q` → **6 passed** (SMTP mocked; does not catch live DetachedInstanceError) |
| 4. UI Orders Email invoice controls | PASS | `/staff/orders` → Print invoice opens modal with `factura-email-to` + `factura-email-send` |
| 4. UI Orders send → success toast | **FAIL** | Send triggers API 500; toast **Could not email invoice** (not success / not clear SMTP-missing) |
| 5. UI Waiter Email invoice path | PARTIAL | `HEADLESS=1 node front/scripts/test-waiter-email-invoice.mjs` → modal/search/guest form **PASS**; send left modal open (soft OK in script) but underlying API is 500 |
| 6. Resend / already-sent hint | **FAIL** | Cannot verify: no successful first send, so `invoice_email_sent_at` not stamped; Orders modal `factura-email-already-sent` absent on tested order |
| 7. Guest display stores only (docs/0078) | PASS | `docs/0078-customer-facing-display.md` states display stores `order.invoice_email` and does not auto-send; points to staff `#549` send path |
| 8. Front build clean | PASS | Landing 200; `docker logs --since 15m pos-front` showed no TS/NG bundle errors |

- **Overall:** **FAIL**
- **Failed criteria:** API send 200; Orders success toast; resend/already-sent (blocked by send bug)
- **Root cause (for coder):** `sqlalchemy.orm.exc.DetachedInstanceError` on `Tenant` when `email_svc.send_email` → `_uses_tenant_smtp(tenant)` reads `tenant.smtp_user` / `smtp_password` after the session has detached/expired the instance (`back/app/email_service.py` ~51 via `invoice_email.send_order_invoice_email`). Pytest mocks `send_order_invoice_email`, so unit tests stay green.
- **Product owner feedback:** Staff can open Email invoice on Orders and Waiter, but the real send path crashes with 500 instead of delivering mail or a clear SMTP error. Fix the tenant/session lifetime around SMTP send (eager-load or pass plain SMTP flags) and add a non-mocked integration test so this does not regress. Resend UX can be re-checked only after a successful first send.
- **URLs tested:**
  1. `http://127.0.0.1:14202/login?tenant=1`
  2. `http://127.0.0.1:14202/dashboard`
  3. `http://127.0.0.1:14202/staff/orders`
  4. `http://127.0.0.1:14202/waiter` (via `test-waiter-email-invoice.mjs`)
  5. `http://127.0.0.1:14202/api/health`
  6. `http://127.0.0.1:14202/api/orders/{id}/invoice-email` (cookie auth)

### Relevant log excerpts

```
INFO: POST /orders/666/invoice-email HTTP/1.1" 422 Unprocessable Entity
INFO: POST /orders/666/invoice-email HTTP/1.1" 500 Internal Server Error
INFO: POST /orders/253/invoice-email HTTP/1.1" 500 Internal Server Error
...
File "/app/app/email_service.py", line 51, in _uses_tenant_smtp
  return bool(tenant and tenant.smtp_user and tenant.smtp_password)
sqlalchemy.orm.exc.DetachedInstanceError: Instance <Tenant ...> is not bound to a Session;
attribute refresh operation cannot proceed
```

## Coder retest notes (2026-12-06T13:58:45Z)

- Pytest: `7 passed` including `test_send_survives_session_commit_without_detached_tenant`.
- Live API (cookie auth, order 666): invalid → 422; send → **200** `ok`; resend → **200** `already_sent: true`.
- Back logs: `Invoice email sent order_id=666` with no DetachedInstanceError.

## Test report (re-test after DetachedInstanceError fix)

- **Date/time (UTC):** 2026-12-06T13:59:23Z start → 2026-12-06T14:01:55Z end
- **Log window:** ~2026-12-06 13:58-14:02 UTC (`docker logs --since 15m pos-back` / `pos-front`)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Pytest `tests/test_order_invoice_email.py` (7), live `POST /orders/{id}/invoice-email` (422 / first send / resend), Orders Print Factura → Email invoice UI + toast, Waiter floor Email invoice send + toast, docs `0017`/`0078`, front build, DetachedInstanceError absence after fix

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| 1. SMTP configured / stack up | PASS | `/api/health` 200; sends return 200 (not SMTP-missing 400) |
| 2. API bad email → 422 | PASS | `POST /api/orders/666/invoice-email` `{"to_email":"not-an-email"}` → **422** `Invalid email address` |
| 2. API valid first send → 200 ok | PASS | Order **483** → **200** `ok` `already_sent:false` `sent_at=2026-12-06T14:00:06.195329+00:00` |
| 2. API resend → already_sent | PASS | Order **483** / **666** → **200** `already_sent:true` with `previous_sent_at` set |
| 3. Pytest suite (7 passed) | PASS | `docker compose exec back python -m pytest tests/test_order_invoice_email.py -q` → **7 passed** incl. `test_send_survives_session_commit_without_detached_tenant` |
| 4. UI Orders Email invoice + success toast | PASS | `/staff/orders` → `button.btn-print` → modal `factura-email-to` / `factura-email-send`; send → **200**; toast **Invoice emailed again (was already sent before)**; already-sent hint visible |
| 5. UI Waiter Email invoice + success toast | PASS | Plain send (no new billing link): modal → to `ralf.roeber@amvara.de` → **200** `ok`; toast same resent copy; modal closed. Note: guest-form path that **links** a new billing customer on fiscally locked order **666** can still **409** (`assert_order_fiscally_mutable`); out of #549 SMTP/detached scope; covered by #562 |
| 6. Resend / already-sent hint | PASS | API `already_sent:true`; Orders modal `factura-email-already-sent` text present |
| 7. Guest display stores only (docs/0078) | PASS | `docs/0078` states display stores email only / no auto-send; points to staff #549; `docs/0017` documents Email invoice |
| 8. Front build clean | PASS | Landing 200; `docker logs --since 15m pos-front` no TS/NG bundle errors |
| 9. No DetachedInstanceError on send path | PASS | Post-reload window shows `Invoice email sent order_id=...` with **200**; no new DetachedInstanceError after 13:58 reload (older traceback only pre-fix) |

- **Overall:** **PASS**
- **Product owner feedback:** Staff can email Factura from Orders and Waiter again after the SMTP snapshot fix; first send and resend both return honest `already_sent` metadata and toasts. Pytest now covers the commit-then-send path so DetachedInstanceError should not regress. Fiscal 409 when attaching a new guest customer to a locked order is a separate guest-link edge case, not a send-stack failure.
- **URLs tested:**
  1. `http://127.0.0.1:14202/api/health`
  2. `http://127.0.0.1:14202/login?tenant=1`
  3. `http://127.0.0.1:14202/dashboard`
  4. `http://127.0.0.1:14202/staff/orders`
  5. `http://127.0.0.1:14202/waiter`
  6. `http://127.0.0.1:14202/api/orders/666/invoice-email`
  7. `http://127.0.0.1:14202/api/orders/483/invoice-email`

### Relevant log excerpts

```
INFO: POST /orders/666/invoice-email HTTP/1.1" 422 Unprocessable Entity
INFO: Invoice email sent order_id=483 tenant_id=1 already_sent=False
INFO: POST /orders/483/invoice-email HTTP/1.1" 200 OK
INFO: Invoice email sent order_id=483 tenant_id=1 already_sent=True
INFO: Invoice email sent order_id=666 tenant_id=1 already_sent=True
INFO: POST /orders/666/invoice-email HTTP/1.1" 200 OK
```
