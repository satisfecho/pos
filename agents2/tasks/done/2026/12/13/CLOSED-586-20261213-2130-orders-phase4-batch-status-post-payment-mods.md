---
## Closing summary (TOP)

- **What happened:** Orders Phase 4 first slice (batch item status, mark-delivered, unpaid staff replace) was implemented and tester-verified.
- **What was done:** Shipped `batch-status` / `mark-delivered` / unpaid `replace` APIs, waiter Deliver-all-ready and Orders replace UI, docs updates, and pytest coverage; post-payment refund/fiscal and related follow-ons left deferred.
- **What was tested:** 6 pytest cases plus live API/UI checks (batch, held reject, mark-delivered, waiter single call, unpaid replace, paid 400, audit, docs, regression) - overall PASS.
- **Why closed:** All acceptance criteria for this slice passed; deferred items are documented follow-ons, not blockers.
- **Closed at (UTC):** 2026-12-13 23:01
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-13T22:55:03Z; end 2026-12-13T23:00:40Z. Log window: `docker logs --since 15m` on `pos-front` / `pos-back`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `d9898e423`.
3. **What was tested:** pytest batch/replace suite; live API batch-status / held reject / mark-delivered / unpaid replace / paid replace 400 / `item_replace` audit; waiter Deliver all ready (single `mark-delivered`); staff Orders edit modal Replace controls; docs gate; home/health regression.
4. **Results:**
   - Backend unit (6 tests): **PASS** - `pytest tests/test_order_item_batch_replace.py -q` → `6 passed in 2.80s`.
   - API batch-status (≥2 lines, order status): **PASS** - order 995 items 987→preparing, 988→ready; response `status=updated`, `order_status=preparing`.
   - API held reject: **PASS** - after hold, batch-status → 400 `Item 987 is held; fire it before changing status`.
   - API mark-delivered: **PASS** - order 995 items 987/988 → delivered; `order_status=completed`.
   - Waiter deliver-all (one request + toast): **PASS** - `/waiter` → edit → `waiter-floor-deliver-all-ready`; exactly 1 `PUT .../items/mark-delivered` (order 999); toast/success text present.
   - Orders replace UI (unpaid): **PASS** - `/staff/orders` edit modal shows `orders-replace-item` + panel + confirm; replace completed (`PUT .../1000/items/998/replace` 200 `item_replaced`). Puppeteer could not enable ngModel select for confirm click; controls present and API path used by UI verified.
   - Paid replace blocked: **PASS** - order 701 replace → 400 `Cannot replace items on a paid order...`; UI gates via `canReplaceEditItem` (`paid_at` / `status===paid`).
   - Audit `item_replace`: **PASS** - `GET /orders/995/change-events` includes `action: item_replace` for item 989.
   - Regression home/health + front compile: **PASS** - `/` and `/api/health` 200; no Angular/TS compile errors in front logs (15m).
   - Docs gate: **PASS** - `docs/0007` marks batch/mark-delivered/unpaid replace ✅ and refund/post-payment ❌; `docs/0008` ships batch/mark-delivered and keeps post-payment open; `docs/0096` lists `item_replace`.
5. **Overall:** **PASS**
6. **Product owner feedback:** This slice is ready for kitchen/waiter batch status and unpaid staff replace without inventing fiscal refunds. Waiter “Deliver all ready” correctly batches into one API call. Follow-ons (post-payment replace, customer replace, auto ready→delivered) remain correctly deferred.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/waiter
   4. http://127.0.0.1:14202/staff/orders
   5. http://127.0.0.1:14202/ (regression)
   6. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts:**
   - `PUT /orders/995/items/batch-status` 200; held batch 400; `PUT /orders/995/items/mark-delivered` 200
   - `PUT /orders/995/items/989/replace` 200; `PUT /orders/701/items/711/replace` 400
   - `PUT /orders/999/items/mark-delivered` 200 (waiter UI single call)
   - `PUT /orders/1000/items/998/replace` 200
   - front: no compile errors in 15m window
