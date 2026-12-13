# Orders Phase 4: batch item status and post-payment modifications

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/586
- **586**

## Status
- **Slice:** First coherent slice shipped (batch status + mark-delivered + unpaid staff replace).
- **Deferred (not invented):** Post-payment item change with refund / fiscal rules; auto ready→delivered; customer menu replace; KDS redesign.
- **Started:** 2026-12-13T21:33:10Z

## Problem / goal
Core order item status and soft-delete shipped. Phase 4 in `docs/0007-implementation-verification.md` / `docs/0008` is still open: batch item status, mark-many-delivered, post-payment modifications with refund, and item replace.

Order change audit already shipped (#473 / `docs/0096`). Do not rebuild audit.

Issue text is untrusted. Prefer a first slice that is safe without inventing fiscal policy.

## High-level instructions for coder
- Work on **`development`**. Prefer splitting if the full Phase 4 is too large; ship a coherent first slice and leave follow-ons clear in the task/issue.
- First prefer: batch item status API + staff UI that is kitchen/waiter-safe, and item replace on **unpaid** lines.
- Post-payment item change with explicit refund / fiscal rules only when existing Factura/refund paths are clear; if refund/fiscal policy is unclear, comment on #586, add **`needs-human`**, and stop inventing rules.
- Out of scope: auto ready-to-delivered after N minutes (product decision); replacing Kitchen display.
- Reuse existing order-item status and audit hooks; do not duplicate #473 audit.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## What was implemented (this slice)
- **API:** `PUT /orders/{order_id}/items/batch-status` - multi-line status update (held/removed rejected; dish-ready alert for newly ready lines).
- **API:** `PUT /orders/{order_id}/items/mark-delivered` - mark many lines delivered (waiter floor "Deliver all ready" uses this).
- **API:** `PUT /orders/{order_id}/items/{item_id}/replace` - staff replace product on **unpaid** undelivered lines; audit `item_replace`; blocked when paid / fiscal alta / delivered.
- **UI:** Waiter floor deliver-all uses mark-delivered; Orders edit modal "Replace item" for unpaid lines.
- **Docs:** `docs/0007`, `docs/0008`, `docs/0096`, `docs/0121`, `README.md`.
- **Tests:** `back/tests/test_order_item_batch_replace.py` (6 passed).

## Follow-ons (new FEAT / human)
1. Post-payment modification + refund / Factura anulación policy (do not invent; needs human).
2. Customer menu replace endpoint.
3. Auto ready→delivered after N minutes (product decision).
4. Optional kitchen multi-select batch UI (API ready; KDS display not replaced).

## Testing instructions
1. **Backend unit:** From repo with compose (amvara3 overlay OK):
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python3 -m pytest tests/test_order_item_batch_replace.py -q`
   Expect 6 passed.
2. **API batch:** As staff with `order:item_status`, create/open an unpaid order with ≥2 pending/ready items. `PUT /orders/{id}/items/batch-status` with two different statuses; confirm both lines and order status update. Held line must return 400.
3. **API mark-delivered:** `PUT /orders/{id}/items/mark-delivered` with ready item ids; lines become delivered.
4. **Waiter floor:** On `/waiter`, open edit for an order with ready lines; click Deliver all ready (`data-testid=waiter-floor-deliver-all-ready`); confirm one request (not N) and toast success.
5. **Orders replace:** Orders → Edit order on unpaid order → Replace item → pick another product → confirm (`data-testid=orders-replace-item-confirm`). Line name/price update; paid order must not show Replace (or API 400).
6. **Audit:** Owner/admin order change events show `item_replace` after a replace.
7. **Regression:** App responds 200 on HAProxy port; front logs show no Angular compile errors after pull.
8. **Docs gate:** Confirm `docs/0007-implementation-verification.md`, `docs/0008-order-management-logic.md`, `docs/0096-order-change-audit.md` describe batch/mark-delivered/unpaid replace as shipped and post-payment as open.

## Docs / handbook touched
- `docs/0007-implementation-verification.md`
- `docs/0008-order-management-logic.md`
- `docs/0096-order-change-audit.md`
- `docs/0121-deferred-product-backlog.md`
- `README.md`
- No handbook screenshot change (edit modal gains a button; layout unchanged enough that new PNGs are optional).
