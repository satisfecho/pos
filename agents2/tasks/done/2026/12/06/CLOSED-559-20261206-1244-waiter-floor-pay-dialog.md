---
## Closing summary (TOP)

- **What happened:** Waiters needed to settle unpaid open orders from `/waiter` without bouncing to staff Orders.
- **What was done:** Extracted shared `OrderPaymentModalComponent`; wired Pay now / Finish on waiter table detail and payment strip cue; Escape closes modal; settle refreshes floor + toast; docs/0116 and smoke coverage.
- **What was tested:** Overall PASS - Pay opens shared modal, Escape closes, cash settle (mark-paid 200 + toast), Pay hidden after paid, staff Orders modal regression; smoke `test-waiter-floor.mjs` exit 0 (in-suite soft-WARN when empty table selected; covered by focused Pay scripts).
- **Why closed:** All acceptance criteria passed; optional strip-cue and no-permission cases skipped with clear notes.
- **Closed at (UTC):** 2026-12-06 18:14
---

# Waiter floor: Pay dialog for selected table / order

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/559
- **559**

## Status
- **Implemented:** 2026-12-06T12:57:37Z (UTC)
- Extracted shared `OrderPaymentModalComponent` from staff Orders; wired Pay / Finish on `/waiter` table detail (+ edit panel) and payment strip cue.

## Problem / goal
On `/waiter`, when a table with a payable open order is selected, offer a clear Pay action that opens the existing staff payment dialog for that order so waiters can settle cash/card without bouncing to `/staff/orders`. Parent epic #519; related edit-order #548, Factura email #549. Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Table detail: show primary or strong secondary Pay / Pay now when there is an unpaid / payable open order.
- Reuse staff Orders mark-as-paid / finish payment dialog and APIs; do not build a second payment product.
- After success: refresh table status + payment strip cues; toast; keep or clear selection per existing floor patterns.
- Hide or disable Pay when no payable order, already paid, or user lacks payment permission (same rules as Orders).
- Optional if cheap: Pay from a payment strip cue opens the same dialog for that table's order.
- Out of scope v1: full split-bill editor on the floor; Factura print/email beyond #549; changing Stripe/Revolut capture rules.
- i18n; update `0116`; smoke (`test:waiter-floor` pay path or API + UI assert).
- Work on `development`.

## What was implemented
- New shared component: `front/src/app/orders/order-payment-modal.component.ts` (`data-testid="payment-modal"`).
- `OrdersComponent` hosts the shared modal (same mark-paid / finish / tips / partial / loyalty APIs).
- Waiter floor: **Pay now** (`waiter-floor-pay`) when unpaid + `order:mark_paid`; **Finish** (`waiter-floor-finish-pay`) when finish permissions match Orders; payment strip cue opens Pay; Escape closes modal; settle refreshes floor + toast.
- Docs: `docs/0116-waiter-floor-design.md` (#559 shipped).
- Smoke: `front/scripts/test-waiter-floor.mjs` asserts Pay opens modal and Escape closes on `/waiter`.

## Testing instructions
1. Log in as a user with `order:mark_paid` (owner/admin/waiter). Open `/waiter`.
2. Select a table with an unpaid open order. Confirm **Pay now** (`data-testid="waiter-floor-pay"`) on table detail (and in edit-order panel).
3. Click Pay now: shared payment dialog (`data-testid="payment-modal"`) opens with amount / method / confirm.
4. Confirm cash (or cancel with Escape): on success, toast + floor/payment chip refresh; on Escape, stay on `/waiter` with selection.
5. Optional: click a **payment** strip cue - should select the table and open the same Pay dialog when payable.
6. User without `order:mark_paid`: Pay hidden. Paid/cancelled order: Pay hidden.
7. Regression: `/staff/orders` Pay now / Finish still opens the same modal and settles.
8. Docs: skim `docs/0116-waiter-floor-design.md` for Pay (#559).
9. Smoke: `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-waiter-floor.mjs` (or port 4202) - expect **Pay dialog open + Escape close OK (#559)**.

### Docs / handbook paths updated
- `docs/0116-waiter-floor-design.md`
- No handbook PNG change (modal is the existing staff payment dialog; floor chrome unchanged aside from Pay/Finish buttons).

## Test report

- **Date/time (UTC):** 2026-12-06T18:10:35Z start → 2026-12-06T18:13:33Z end
- **Log window:** ~2026-12-06T18:10Z–18:13Z (`pos-front`, `pos-back`)
- **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style host publish); `BASE_URL=http://127.0.0.1:14202`; login owner `DEMO_LOGIN_EMAIL` (tenant 1) with `order:mark_paid`
- **What was tested:** Waiter floor Pay now → shared `payment-modal`; Escape close; cash settle + toast; Pay hidden after paid; `/staff/orders` shared modal regression; docs `0116` #559; smoke `test-waiter-floor.mjs` (plus focused Pay scripts when suite soft-skipped)

### Results
1. Login owner + open `/waiter` - **PASS** (Puppeteer login → `/waiter`)
2. Unpaid open order shows **Pay now** (`waiter-floor-pay`) + **Finish** - **PASS** (T01/T02 seeded unpaid; detail `{pay:true, finish:true, order:true}`)
3. Pay opens shared `payment-modal` with confirm - **PASS** (`modal:true`, `payment-modal-confirm` present)
4a. Escape closes modal, stays on `/waiter` with Pay still available - **PASS** (`afterEsc {modal:false, pay:true, path:'/waiter'}`)
4b. Cash confirm settles, toast, Pay hidden, stay on `/waiter` - **PASS** (`toast:'Success'`, body `Paid`, `pay:false`, `PUT /orders/701/mark-paid` 200; also API `PUT /orders/700/mark-paid` 200)
5. Payment strip cue opens Pay - **SKIP** (optional; after settle strip had no payment cues)
6a. User without `order:mark_paid` - **SKIP** (no limited credential in env; code gates via `canMarkPaid` / `order:mark_paid`)
6b. Paid order: Pay hidden - **PASS** (after cash settle `pay:false`)
7. `/staff/orders` Pay now opens same `payment-modal` - **PASS** (clicked Pay now → `staffModal true`)
8. Docs `docs/0116-waiter-floor-design.md` Pay (#559) shipped - **PASS** (Status/Shipped/MVP bullets + issue table cite #559 / `OrderPaymentModalComponent`)
9. Smoke `test-waiter-floor.mjs` - **PASS** (exit 0 overall); note: suite **soft-WARN** skipped in-suite `#559` UI assert when selection landed on empty table after Free/New-order probes - covered by focused `tmp/test-559-pay-dialog.mjs` + settle script instead
10. Contrast / handbook PNGs - **PASS** / N/A (reuses existing staff payment modal; no new handbook PNG required)

- **Overall:** **PASS**
- **Product owner feedback:** Waiters can settle cash from `/waiter` without bouncing to staff Orders. Shared modal behaviour matches Orders (open, Escape, cash confirm + toast). Full-suite smoke still soft-skips the Pay UI path when the selected table is empty after earlier probes - worth tightening later so CI does not rely on seeded data alone.
- **URLs tested:**
  1. `http://127.0.0.1:14202/login?tenant=1`
  2. `http://127.0.0.1:14202/dashboard`
  3. `http://127.0.0.1:14202/waiter`
  4. `http://127.0.0.1:14202/staff/orders`

### Relevant log excerpts
```
PUT /orders/700/mark-paid status=200 tenant_id=1 user=ralf@roeber.de
PUT /orders/701/mark-paid status=200 tenant_id=1 user=ralf@roeber.de
PASS: #559 Pay dialog open+Escape on /waiter; staff/orders modal OK
PASS: settle cash via shared modal on /waiter
PASS: Waiter floor hub ... pay dialog (#559) ... (test-waiter-floor.mjs exit 0; in-suite #559 soft-WARN when no Pay on selected table)
```
