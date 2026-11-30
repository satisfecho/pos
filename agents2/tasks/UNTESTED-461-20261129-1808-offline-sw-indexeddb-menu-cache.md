# Offline service worker + IndexedDB menu cache (#461)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/461
- **461**

## Status
- **UNTESTED** - implementation complete; awaiting tester
- **Started:** 2026-11-30T07:40:13Z
- **Implemented:** 2026-11-30T07:48:00Z

## Problem / goal
Staff offline cash + deferred-card queue already works (#319/#333), but product/table data is a thin online refresh into localStorage. Extend the offline MVP with a **service worker + IndexedDB** durable cache for menu/product and take-away table assets so short network blips do not empty the offline sale UI.

## High-level instructions for coder
- Read `docs/0063-offline-capable-client.md` (phase 1), `ROADMAP.md`, and closed #458 policy.
- Implement durable read cache (IndexedDB preferred) for products + take-away tables used by offline sale; refresh while online.
- Add or wire a service worker / PWA asset caching path consistent with the Angular app in this repo. Prefer the smallest change that works.
- Keep `POST /orders/offline-cash` cash + deferred-card queue/sync behavior.
- **Do not** store PAN/CVV or cardholder data. **Do not** allocate fiscal numbers offline.
- Update `docs/0063` acceptance for this phase and `CHANGELOG.md`.
- Work on **`development`**. Smoke: front build clean; offline sale still enqueueable with cached catalog when API is down (manual or Puppeteer).

## What was implemented
- **IndexedDB** durable menu cache (`front/src/app/services/offline-menu-idb.ts`, DB `pos_offline_v1` / store `menu_cache`): products (id, name, price_cents) + take-away table; refreshed while online via `OfflineOrderQueueService.refreshCacheFromServer`.
- localStorage mirror kept for fast first paint + migration of pre-#461 cache into IDB.
- **Service worker** `front/public/sw-offline-cache.js` (network-first same-origin GET; never `/api/` or `/ws`); registered from `OfflineServiceWorkerService` at App bootstrap.
- Offline sale UI: cache updated-at, stale hint (>2h), and clear "cannot sell offline" when products or Take Away table are missing while disconnected.
- Docs: `docs/0063` phase 1 acceptance checked; `CHANGELOG` / `ROADMAP` updated; nginx serves SW with no-cache.
- Cash / deferred-card queue + `POST /orders/offline-cash` unchanged; no cardholder or fiscal data in cache.

## Testing instructions
1. **Front build:** Confirm `docker logs --since 10m pos-front` shows `Application bundle generation complete` with no TS/NG errors after the change.
2. **SW served:** `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/sw-offline-cache.js` (or host HAProxy port) returns **200**; body mentions `pos-offline-shell-v1`.
3. **Landing / app up:** `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/` returns **200**. Prefer `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version` when Chrome/Chromium works for Puppeteer on the host.
4. **Backend regression:** `docker compose exec back python -m pytest tests/test_offline_cash_order.py -q` - expect **4 passed**.
5. **Staff offline path (manual / DevTools):**
   - Log in as staff with `order:update_status` + `order:mark_paid`; open **Orders** offline sale panel.
   - While online, click **Refresh cache** (or wait for auto refresh). In Application → IndexedDB, confirm `pos_offline_v1` / `menu_cache` has products + take-away table. UI shows "Menu cache: …".
   - DevTools → Network → Offline (or block `/api`). Confirm products still listed; enqueue **cash** and **card (pay after sync)** sales; queue shows pending. Confirm no PAN/CVV fields anywhere.
   - Go online again; pending items sync via existing `POST /orders/offline-cash` (idempotent). Card-intent orders stay unpaid / needs payment.
   - Clear IndexedDB + localStorage key `pos_offline_cache_v1` while offline: UI shows cannot-sell / no product cache (no empty silent sell).
6. **Policy:** Grep/queue inspection - cache and queue hold product ids/names/qty/`payment_intent` only; no fiscal issue calls from offline path.
