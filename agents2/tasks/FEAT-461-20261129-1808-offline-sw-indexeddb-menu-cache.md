# Offline service worker + IndexedDB menu cache (#461)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/461
- **461**

## Status
- **FEAT** - ready for feature coder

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
