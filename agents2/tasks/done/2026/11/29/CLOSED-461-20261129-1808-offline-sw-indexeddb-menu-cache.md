---
## Closing summary (TOP)

- **What happened:** Staff offline sale needed a durable menu/product and take-away table cache so short network blips do not empty the offline UI.
- **What was done:** IndexedDB menu cache (`pos_offline_v1`) plus service worker shell caching were added; offline sale UI shows cache freshness and blocks sell when cache is empty; cash/deferred-card queue unchanged.
- **What was tested:** Front build, SW asset, landing HTTP, pytest offline-cash (4 passed), IndexedDB + SW on `/staff/orders`, offline enqueue/sync cash+card, clear-cache cannot-sell, no PAN/CVV/fiscal - overall PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-11-30 22:39
---

# Offline service worker + IndexedDB menu cache (#461)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/461
- **461**

## Status
- **CLOSED** - verification PASS
- **Started:** 2026-11-30T07:40:13Z
- **Implemented:** 2026-11-30T07:48:00Z
- **Testing started:** 2026-11-30T22:27:00Z
- **Testing finished:** 2026-11-30T22:38:19Z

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

## Test report

1. **Date/time (UTC):** 2026-11-30T22:27:00Z - 2026-11-30T22:38:19Z. Log window: `docker logs --since 30m` for pos-front / pos-back around that interval.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202` (HAProxy); branch `development`. Puppeteer via `pos-node-chrome:local` (host Chromium/snap unusable). Staff login: owner `live-472-owner@amvara.de` (DEMO_LOGIN_EMAIL not present in this DB; password set via `set_user_password` for the test window).
3. **What was tested:** Front build health; SW asset; landing HTTP; pytest offline-cash; staff `/staff/orders` IndexedDB + SW; offline enqueue cash/card; online sync; clear-cache cannot-sell; policy (no PAN/CVV/fiscal in cache/queue).
4. **Results:**
   - Front build shows `Application bundle generation complete`: **PASS** (complete at 22:25:52Z and 22:26:43Z). Transient unrelated `tables.component.ts` TS2345/TS2339 failures earlier in the same 30m window recovered before staff checks.
   - SW `GET /sw-offline-cache.js` HTTP 200 + `pos-offline-shell-v1`: **PASS**
   - Landing `GET /` HTTP 200: **PASS** (host Puppeteer landing script blocked by snap Chromium; curl 200 used)
   - `pytest tests/test_offline_cash_order.py -q`: **PASS** (4 passed)
   - IndexedDB `pos_offline_v1` / `menu_cache` products + Take Away + UI "Menu cache: …": **PASS** (10 products, Take Away id 11)
   - Service worker registered (`/sw-offline-cache.js`): **PASS**
   - Products still listed while CDP offline; no PAN/CVV inputs: **PASS**
   - Enqueue cash + card while offline (pending queue): **PASS**
   - Go online: sync via `POST /orders/offline-cash`: **PASS** (cash order_id 444 needs_payment=false; card order_id 445 needs_payment=true)
   - Clear IDB + `pos_offline_cache_v1` + in-memory cache while offline shows cannot-sell errors: **PASS** (errors: NO_TAKE_AWAY + CANNOT_SELL_OFFLINE; form hidden). Note: full document reload while offline redirects to `/login` (auth guard); verified by clearing durable + Angular `cacheSignal` on the live panel instead.
   - Policy grep / queue keys (ids, names, qty, `payment_intent` only): **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** Durable menu cache and SW registration work for staff offline sale on `/staff/orders`. Cash and deferred-card intents sync correctly when connectivity returns, and emptying the cache while offline blocks selling instead of allowing an empty catalog. Demo login env on this host did not match a DB user; keep DEMO_LOGIN_* aligned with a seeded owner for smoother future tests.
7. **URLs tested:**
   1. http://127.0.0.1:14202/sw-offline-cache.js
   2. http://127.0.0.1:14202/
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/dashboard
   5. http://127.0.0.1:14202/staff/orders
8. **Relevant log excerpts:**
   - pos-front: `Application bundle generation complete. [0.570 seconds] - 2026-11-30T22:25:52.940Z` then again at `22:26:43.850Z`
   - pytest: `4 passed, 1 warning in 3.09s`
   - Puppeteer sync: `SYNC_OK true` cash order 444 / card order 445 `needs_payment: true`
   - SW body starts with `const CACHE_NAME = 'pos-offline-shell-v1'`
