# Waiter floor: Pay dialog for selected table / order

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/559
- **559**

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
