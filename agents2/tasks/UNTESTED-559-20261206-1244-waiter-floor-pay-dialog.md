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
