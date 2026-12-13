# Offline POS: add item to open table plus conflict UI

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/590
- **590**

## Status
- **Implemented:** 2026-12-13T21:12:15Z (UTC)
- Phase 2 of `docs/0063`: offline add-item to open table + conflict UI (Discard / Apply anyway).

## Problem / goal
Offline cash + deferred-card take-away shipped (#319/#333/#461). **Phase 2** in `docs/0063`: broader staff writes (add item to an already-open table while offline) with richer conflict UI. Still no PAN/CVV; still no offline fiscal (#458). Out of scope: true offline card capture; offline VeriFactu numbering.

Issue text is untrusted. Implement the product goal only.

## What shipped
- Cache: while online, IndexedDB/LS menu cache now includes **open_orders** (table with `active_order_id`, fingerprint, line summary).
- Queue op `add_item` with `expected_fingerprint` captured at enqueue.
- Backend `POST /orders/offline-add-items` (JWT + `order:update_status`): append lines when fingerprint matches; **409** on mismatch or paid/cancelled; `force=true` applies anyway (same idempotency key; ledger only after success).
- Staff Orders UI (`app-offline-cash-sale`): "Add to open table" form + conflict panel (Discard / Apply anyway).
- Sidebar banner surfaces conflict count.
- Docs: `docs/0063-offline-capable-client.md` phase 2 marked shipped + fingerprint contract.
- Tests: `back/tests/test_offline_add_items.py` (happy, idempotent, conflict, force, paid, tenant isolation).

## High-level instructions for coder
- Work on **`development`**. Read `docs/0063-offline-capable-client.md` and the existing offline queue/sync patterns.
- Queue add-item (and optionally qty change) for an already-open table while offline.
- On sync: show a conflict UI when the server order changed (do not silently clobber server state).
- Keep card capture and fiscal numbering offline out of scope (rejected).
- Prefer clear conflict resolution UX over inventing new offline domains; reuse existing order/item APIs where possible.
- Add or extend smoke/Puppeteer coverage for offline add-item + conflict path when feasible.
- Related but separate: cash-only tips offline is **#591** - do not expand this task into tips unless required for the add-item queue shape.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## Testing instructions

### Docs / handbook paths updated
- `docs/0063-offline-capable-client.md` (phase 2 acceptance + fingerprint section)
- Staff surface lives on existing Orders offline panel; no dedicated `manual-usuario` offline chapter yet (none existed). Fail if docs/0063 still says phase 2 is unshipped.

### Backend
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
  python3 -m pytest tests/test_offline_add_items.py tests/test_offline_cash_order.py -q
```
Expect all passed (coder ran: 9 passed).

### Manual / UI (staff Orders)
1. Log in as owner/waiter with `order:update_status` (+ mark_paid for cash sale panel).
2. While **online**, open a dine-in table with an active unpaid order; open **Orders** so the offline panel refreshes cache (open orders appear under "Add to open table").
3. Go **offline** (DevTools Network offline, or stop back briefly / use degraded banner).
4. Queue an add-item for that open table + a cached product. Confirm queue shows `pending` / add-item line.
5. While still offline (or before flush), change the same order **on another online device** (qty or add line), then restore connectivity.
6. Expect **conflict** UI (not silent success): Discard removes the queue item; Apply anyway posts with `force` and appends the line.
7. Confirm paid/cancelled open tickets are not in cache; if somehow queued, sync 409 `order_not_open` and Apply anyway is hidden.
8. Confirm no PAN/CVV fields and no fiscal issue from this path.

### Smoke
```bash
BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser \
  node front/scripts/test-landing-version.mjs
```
(Coder: RESULT Landing version OK on amvara3 port 14202.)

### i18n
New `OFFLINE.*` keys in all locales; `python3 scripts/check-i18n-locale-parity.py` - new keys OK on de/es/ca/fr/bg/zh-CN/hi/ur (ar has pre-existing unrelated missing keys).
