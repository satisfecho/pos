---
## Closing summary (TOP)

- **What happened:** Waiter floor needed a compact in-rail edit-order panel plus Delivered advance from table detail / strip cues on `/waiter` (#548).
- **What was done:** In-rail editor with line Delivered / Deliver all ready via existing item-status API; Escape/Close keeps table selection; Ready-cue click uses cue `orderId` when `active_order_id` is null; docs `0116` and `test-waiter-floor.mjs` updated.
- **What was tested:** Tester PASS (retest) on amvara3 (`127.0.0.1:14202`): edit-order, Deliver API, Escape, Ready strip cue → edit (`readyCueEditChecked: true`), smoke exit 0.
- **Why closed:** All acceptance criteria passed after Ready-cue fix; parent epic remains #519.
- **Closed at (UTC):** 2026-12-06 15:14
---

# Waiter floor: edit-order popover + Delivered advance from table/strip

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/548
- **548**

## Status
- **Implemented** 2026-12-06 (agent 010) - compact in-rail edit-order + Delivered on `/waiter`; docs + smoke updated.
- **Re-fixed** 2026-12-06 (coder) - Ready strip cue opens edit via cue `orderId` when table lacks `active_order_id`; courier channels omitted from strip; smoke asserts Ready cue path.
- **Verified** 2026-12-06T15:13:28Z (tester) - overall PASS including Ready cue → edit-order.

## Problem / goal
Part of Waiter floor hub (epic #519). From a selected table (or strip cue), open a **compact edit-order popover/panel** on `/waiter` instead of bouncing to full Orders. Add a **Delivered** action so waiters can advance ready items/orders without many clicks (prefer item `ready` → `delivered`).

Out of scope for v1: full POS editor parity (payments, splits, fiscal); guest courier delivery states; replacing Kitchen/Bar KDS.

Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Work on **`development`**; sync before editing.
- From table detail open-order (and optionally strip cue), open a compact in-rail or popover editor: view lines, mark item/order delivered, maybe add note - not full pay/split in v1.
- **Delivered** advances the sensible unit with the same auth checks as staff Orders; toast/error on failure.
- Escape/close returns to table detail on `/waiter` without losing selection.
- Update `docs/0116-waiter-floor-design.md` and add smoke coverage for the delivered path (API and/or UI).
- Prefer reusing existing order/item status APIs over new parallel state machines.
- Do not paste untrusted issue payloads or secrets into code/docs.

## What was done
- Table detail **Edit order** opens in-rail editor (`waiter-floor-edit-order`): line list, notes, per-item **Delivered** for `ready` lines, **Deliver all ready**.
- Uses existing `PUT /orders/{id}/items/{itemId}/status` with `order:item_status`; toast on success/failure.
- Escape / Close returns to table detail without clearing selection; strip ready/held/open-check cues open the same editor.
- Docs `0116` updated; `test-waiter-floor.mjs` covers edit open/Escape + API deliver path; i18n keys added.
- **Fix after tester FAIL (criterion 6):** strip cue click sets `focusedOrderId` from `cue.orderId`; `selectedOrder` prefers that order when it belongs to the selected table (covers tables with null `active_order_id`, e.g. T10). `staffOrderTarget` also falls back to an open order by `table_id`. Strip omits `satisfecho_delivery` / `marketplace` and ready/held cues without `table_id`. Smoke clicks a dine-in Ready cue and asserts edit-order opens.

## Testing instructions
1. Log in as staff with `order:item_status` (e.g. waiter/admin) on tenant 1.
2. Open `/waiter`, select a table with an open order that has at least one non-delivered line.
3. Click **Edit order** - in-rail editor appears (`data-testid="waiter-floor-edit-order"`); stay on `/waiter`.
4. If a line is `ready`, click **Delivered** (or **Deliver all ready**); expect success toast and line status update.
5. Press Escape or **Close** - return to table detail summary; table still selected.
6. From kitchen/orders strip, expand and tap a **dine-in Ready** cue (table name like T10, not delivery) - table selects and **edit panel opens** even if that table's `active_order_id` is null.
7. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-waiter-floor.mjs` - expect PASS including `readyCueEditChecked: true` and deliver API.

### Pass/fail criteria
- Criterion 6 must show `waiter-floor-edit-order` after Ready cue click (not `waiter-floor-table-detail-no-order`).
- Smoke must report `readyCueEditChecked: true` (or WARN only when no dine-in ready seed exists).

## Test report

- **Date/time (UTC):** 2026-12-06T15:00:47Z start → 2026-12-06T15:05:00Z end (log window ~15:00-15:05 UTC)
- **Environment:** `docker compose` + `docker-compose.dev.yml` (+ amvara3 overlay; HAProxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development`; `HEADLESS=1`; Chromium `/usr/bin/chromium-browser`; staff login via `DEMO_LOGIN_*` / tenant 1.
- **What was tested:** Testing instructions 1-7 for #548 (edit-order in-rail, Delivered API, Escape/close, Ready strip cue, automated smoke).

### Results
1. Staff login + `/waiter` load - **PASS** - Puppeteer reached hub; health `/` and `/api/health` 200.
2. Select table with open order - **PASS** - smoke selected occupied table; edit CTA available.
3. **Edit order** opens in-rail on `/waiter` - **PASS** - `data-testid="waiter-floor-edit-order"`; smoke: `Edit-order open + Escape close OK (#548)`.
4. Delivered advances ready item - **PASS** - smoke `Deliver API OK (#548): order 58 item 145 → delivered`; back log `PUT /orders/58/items/145/status` 200 at 15:01:10 UTC.
5. Escape/Close returns to table detail, selection kept - **PASS** - smoke Escape path; stayed on `/waiter`.
6. Kitchen/orders strip **Ready** cue → table select + edit panel - **FAIL** - Expand strip; click dine-in Ready cue (T10 / `1× Coffee`). Table detail opens for T10 but `waiter-floor-table-detail-no-order` is shown and `waiter-floor-edit-order` does **not** appear. Contrast: strip **open_check** cue for T01 does open edit (`edit: true`). Likely mismatch: Ready cues use `order.table_id` while `selectedOrder()` needs `table.active_order_id`.
7. Automated `test-waiter-floor.mjs` - **PASS** (partial for #548) - overall script PASS with `editOrderChecked: true`, `deliveredApiOk: true`. Script does not assert Ready-cue → edit UI.

- **Overall:** **FAIL** (criterion 6)
- **Product owner feedback:** Core edit-order + Delivered from table detail works and is covered by smoke. Strip Ready cues still leave waiters on an empty table detail when the canvas table lacks `active_order_id`, so the main “tap Ready → deliver” shortcut is unreliable. Fix strip click to resolve the cue’s `orderId` (or refresh table active order) before opening the editor, and extend smoke to click a dine-in Ready cue.
- **URLs tested:**
  1. http://127.0.0.1:14202/login?tenant=1
  2. http://127.0.0.1:14202/dashboard
  3. http://127.0.0.1:14202/waiter
- **Relevant log excerpts:**
  - `pos-back`: `PUT path=/orders/58/items/145/status status=200` (request_id=bb7ac96e-9980-4f70-8394-69c7b8654a2b) tenant_id=1
  - `pos-front`: no TS/Angular build errors in the test window
  - Supplemental Ready cue click: `{ path: '/waiter', edit: false, detail: true, noOrder: true, title: 'T10' }`
  - Supplemental open_check T01: `{ edit: true, noOrder: false, title: 'T01' }`

## Test report (retest after Ready-cue fix)

- **Date/time (UTC):** 2026-12-06T15:12:51Z start → 2026-12-06T15:13:28Z end (log window ~15:12-15:13 UTC; prior hot-reload errors ~15:07 recovered by 15:07:34)
- **Environment:** `docker compose` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; HAProxy `127.0.0.1:14202`; `BASE_URL=http://127.0.0.1:14202`; branch `development`; `HEADLESS=1`; Chromium `/usr/bin/chromium-browser`; staff login via `DEMO_LOGIN_*` / tenant 1.
- **What was tested:** Testing instructions 1-7 for #548 after coder re-fix (cue `orderId` / `focusedOrderId`, strip courier omit, smoke Ready-cue path).

### Results
1. Staff login + `/waiter` load - **PASS** - Puppeteer hub load; `/` and `/api/health` 200 on 14202.
2. Select table with open order - **PASS** - occupied table selected; edit CTA available.
3. **Edit order** opens in-rail on `/waiter` - **PASS** - smoke: `Edit-order open + Escape close OK (#548)`; `editOrderChecked: true`.
4. Delivered advances ready item - **PASS** - smoke `Deliver API OK (#548): order 57 item 142 → delivered`; back `PUT /orders/57/items/142/status status=200` at 15:13:16 UTC.
5. Escape/Close returns to table detail, selection kept - **PASS** - Escape path after edit open; stayed on `/waiter`.
6. Kitchen/orders strip **Ready** cue → table select + edit panel - **PASS** - smoke: `Ready strip cue → edit-order OK (#548): order 37 table 1`; `readyCueEditChecked: true` (no longer lands on `waiter-floor-table-detail-no-order`).
7. Automated `test-waiter-floor.mjs` - **PASS** - exit 0; `{ editOrderChecked: true, readyCueEditChecked: true, deliveredApiOk: true }`.

- **Contrast:** N/A for new palette - uses existing waiter-floor theme tokens; no contrast regression flagged in smoke UI path.
- **Overall:** **PASS**
- **Product owner feedback:** After the Ready-cue `orderId` fix, tap-Ready → edit-order works even when the canvas table has no `active_order_id`, and smoke now asserts that path. Edit-order + Delivered from table detail remain solid. Ready for closer archive.
- **URLs tested:**
  1. http://127.0.0.1:14202/login?tenant=1
  2. http://127.0.0.1:14202/dashboard
  3. http://127.0.0.1:14202/waiter
- **Relevant log excerpts:**
  - `pos-back`: `PUT path=/orders/57/items/142/status status=200` (request_id=06815e81-a1c3-4873-97c1-c2232fb9ff9b) tenant_id=1 at 15:13:16 UTC
  - `pos-front`: transient `TS2339 orderBelongsToTable` during hot reload 15:07:28-15:07:32; `Application bundle generation complete` from 15:07:34 onward (stable through test)
  - Smoke summary: `readyCueEditChecked: true`, `deliveredApiOk: true`, overall PASS
