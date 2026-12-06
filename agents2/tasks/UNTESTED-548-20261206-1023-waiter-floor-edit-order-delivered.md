# Waiter floor: edit-order popover + Delivered advance from table/strip

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/548
- **548**

## Status
- **Implemented** 2026-12-06 (agent 010) - compact in-rail edit-order + Delivered on `/waiter`; docs + smoke updated.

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

## Testing instructions
1. Log in as staff with `order:item_status` (e.g. waiter/admin) on tenant 1.
2. Open `/waiter`, select a table with an open order that has at least one non-delivered line.
3. Click **Edit order** - in-rail editor appears (`data-testid="waiter-floor-edit-order"`); stay on `/waiter`.
4. If a line is `ready`, click **Delivered** (or **Deliver all ready**); expect success toast and line status update.
5. Press Escape or **Close** - return to table detail summary; table still selected.
6. From kitchen/orders strip, expand and tap a **Ready** cue - table selects and edit panel opens.
7. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-waiter-floor.mjs` - expect PASS including edit-order + deliver API.
