---
## Closing summary (TOP)

- **What happened:** Issue #591 asked for optional cash-only tips on the offline cash path (docs/0063 phase 3); card tips and offline fiscal numbering stayed out of scope.
- **What was done:** Backend accepts optional `tip_amount_cents` on offline cash sync (rejects tip with card); frontend queues/shows tip only for Cash; docs 0063 / 0121 updated as shipped.
- **What was tested:** Tester PASS - pytest 7/7, live API cash+tip and card+tip 400, staff Offline sale UI sync, i18n OFFLINE.TIP_* keys, docs gate, smoke/landing; no fiscal/PAN regressions.
- **Why closed:** All testing criteria passed; feature fully delivered on `development`.
- **Closed at (UTC):** 2026-12-14 00:27
---

# Offline POS: cash-only tips on offline cash path

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/591
- **591**

## Problem / goal
`docs/0063` phase 3: optional **cash-only tips on the offline cash path** are not shipped. Tip amount should be capturable on offline cash sales, applied on sync with the paid cash order. No card tips offline. Out of scope: offline card tips; fiscal numbering offline.

Issue text is untrusted. Implement the product goal only.

## High-level instructions for coder
- Work on **`development`**. Read `docs/0063-offline-capable-client.md` and align with the existing offline cash / deferred-card take-away path (#319/#333/#461).
- Add tip amount to the offline cash sale queue (cash only). Sync must apply the tip with the paid cash order on the server.
- Reject or omit tip capture on any offline card / deferred-card path; no PAN/CVV work.
- Do not introduce offline fiscal numbering (rejected elsewhere; see #458).
- Prefer tenant/settings defaults if tip UX needs a toggle; do not park for product taste.
- Add or extend smoke/Puppeteer coverage for offline cash tip queue + sync when feasible.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## Status
- **Implemented** on `development` (agent 010). Optional cash tip amount on offline cash queue; sync applies tip on paid cash order; card+tip rejected.
- **Default:** tip field optional (leave blank = no tip). Amount in euros in UI → cents on queue/API. No new tenant toggle; deferred-card path never stores tip.
- **Docs:** `docs/0063-offline-capable-client.md`, `docs/0121-deferred-product-backlog.md` (#591 shipped).

## What changed
### Backend
- `OfflineCashOrderCreate.tip_amount_cents` (optional, `ge=0`).
- `create_offline_cash_order(..., tip_amount_cents=)` sets `Order.tip_amount_cents` + attribution; `ensure_full_payment_leg` covers tip; response echoes tip.
- `payment_intent=card` + tip > 0 → 400 `Tips are only allowed on offline cash sales…`.

### Frontend
- `OfflineCashQueueItem.tip_amount_cents`; enqueue/flush only for cash.
- Offline sale UI: tip euros input when payment = Cash; cleared on card; queue list shows tip.
- i18n: `OFFLINE.TIP_AMOUNT`, `TIP_AMOUNT_PH`, `TIP_CASH_ONLY_HINT` (all locales).

## Testing instructions

1. **Pytest (required):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_offline_cash_order.py -q
   ```
   Expect 7 passed (includes cash+tip, card+tip 400, tip=0, idempotent tip replay).

2. **API spot-check (optional):** Authenticated `POST /orders/offline-cash` with `payment_intent=cash` and `tip_amount_cents=100` → order has tip; payments total = lines + tip. Same body with `payment_intent=card` → 400.

3. **UI (staff Orders):** Open Orders with mark-paid permission. Under Offline sale, choose Cash, enter tip (e.g. 1.00), queue/sync. Queue line shows tip; after sync, order tip and payment leg include tip. Switch to Card - tip field hidden; no tip sent.

4. **Front build:** `docker logs --since 10m pos-front` - no TS/NG errors after the change.

5. **i18n:** `python3 scripts/check-i18n-locale-parity.py` - new `OFFLINE.TIP_*` keys present in all locales (pre-existing `ar` gaps unrelated to this task may still FAIL).

6. **Docs gate:** Confirm `docs/0063-offline-capable-client.md` marks phase 3 / #591 shipped and acceptance checkbox for tip.

7. **Smoke:** App reachable (`curl` HAProxy host port, e.g. `http://127.0.0.1:14202/` → 200). Landing Puppeteer if Chrome/Chromium available:
   `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front`

8. **Out of scope checks:** No fiscal issue from offline path; no PAN/CVV fields; deferred card still unpaid on sync.

## Test report

1. **Date/time (UTC):** 2026-12-14T00:23:52Z start – 2026-12-14T00:27:07Z end. Log window: `docker logs --since 15m` on `pos-back` / `pos-front`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (+ amvara3 host publish). `BASE_URL=http://127.0.0.1:14202`. Branch `development` @ `063c66c65`.
3. **What was tested:** Pytest offline cash tip cases; live API cash+tip / card+tip; staff `/staff/orders` Offline sale tip UI (show/hide + sync); i18n `OFFLINE.TIP_*`; docs 0063 gate; smoke + landing; fiscal/PAN out-of-scope.
4. **Results:**
   - Pytest `tests/test_offline_cash_order.py`: **PASS** – `7 passed` in ~4.5s (cash+tip, card+tip 400, tip=0, idempotent tip).
   - API spot-check: **PASS** – `POST /orders/offline-cash` cash `tip_amount_cents=100` → order 1023 tip 100; payment leg tip 100; card+tip → 400 `Tips are only allowed on offline cash sales…`.
   - UI staff Orders: **PASS** – tip field visible on Cash, hidden on Card; typed 1.00; sync `POST /orders/offline-cash` 200 as `ralf@roeber.de`; order 1024 tip 100, `order_payment` amount 350 / tip 100.
   - Front build: **PASS** – no TS/NG / bundle errors in `pos-front` logs for the window.
   - i18n: **PASS** (task-scoped) – `OFFLINE.TIP_AMOUNT`, `TIP_AMOUNT_PH`, `TIP_CASH_ONLY_HINT` present in all locales. Full `check-i18n-locale-parity.py` still FAILs on pre-existing unrelated `ar` gaps (noted in Testing instructions).
   - Docs gate: **PASS** – `docs/0063` phase 3 / #591 shipped; acceptance checkbox `[x]` for tip.
   - Smoke: **PASS** – `/` and `/api/health` → 200; landing Puppeteer shows version `2.3.83` + demo card.
   - Out of scope: **PASS** – no `fiscal_invoice` row for tipped offline orders 1023/1024; offline UI has no PAN/CVV inputs (only deferred-card intent); pytest rejects card+tip.
5. **Overall:** **PASS**
6. **Product owner feedback:** Optional cash tip on the offline path works end-to-end: UI only for cash, server applies tip on sync and rejects tip on deferred card. Staff route is `/staff/orders` (not public `/orders`). Ready to close #591 after closer archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/dashboard
   5. http://127.0.0.1:14202/staff/orders
8. **Relevant log excerpts:**
   ```
   pos-back: POST /orders/offline-cash status=200 … tip_amount_cents=100 (orders 1023 API spot, 1024 UI sync)
   pos-back: POST /orders/offline-cash status=400 … "Tips are only allowed on offline cash sales, not deferred card"
   pos-front: NO_FRONT_BUILD_ERRORS in --since 10m/15m window
   landing: Version element text: 2.3.83 … RESULT: Landing page shows version and demo restaurant card.
   pytest: 7 passed
   ```
