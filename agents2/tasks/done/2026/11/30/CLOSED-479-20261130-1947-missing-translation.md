---
## Closing summary (TOP)

- **What happened:** Staff Orders showed the raw key `ORDER_STATUS.out_for_delivery` instead of a translated status label.
- **What was done:** Added `ORDER_STATUS.out_for_delivery` to all 10 locale files under `front/public/i18n/`, aligned with existing courier wording.
- **What was tested:** Served en/es/de locales return the new strings; Spanish staff Orders shows "En camino" (Puppeteer PASS); home HTTP 200.
- **Why closed:** All pass criteria met after the second test pass.
- **Closed at (UTC):** 2026-11-30 23:47
---

# BUG: Missing translation

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/479
- **479**

## Status
- **WIP → UNTESTED** - 2026-12-01: added `ORDER_STATUS.out_for_delivery` to all 10 locale files under `front/public/i18n/` (wording aligned with existing `COURIER_ORDERS.STATUS_OUT_FOR_DELIVERY`)
- Prior **TESTING → WIP** failure (2026-11-30T23:31:38Z) was correct: key had been claimed but never landed on `development`
- Served check on `http://127.0.0.1:14202/i18n/{en,es,de}.json` returns the new values; home HTTP `200`
- Nearby scan: `OrderStatus` enum values all have `ORDER_STATUS.*` keys (`delivered` remains as legacy alias); `COURIER_ORDERS.STATUS_*` already covered

## Problem / goal
UI shows a raw / untranslated string (screenshot on the issue). Add the missing i18n key(s) and scan nearby screens for other missing translations in the same flow.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/479 and use the attached screenshot to identify the control and likely ngx-translate key.
- Add the missing entry to all locale files under `front/public/i18n/` (same key everywhere; follow existing language coverage).
- Quickly scan the same screen / adjacent labels for other bare keys or English hard-codes and fix those too if found.
- Work on **`development`**. Follow Angular i18n rules (`.cursor/rules/angular-ngx-translate.mdc`). No `@example.com` in any mail tests.
- Smoke: open the affected UI in at least one non-English locale (e.g. `es`) and confirm the string is translated.

## Implementation notes
- Added `ORDER_STATUS.out_for_delivery` in: `ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ur`, `zh-CN`
- Values: en Out for delivery; es En camino; de Unterwegs; fr En livraison; ca En camí; zh-CN 配送中; hi डिलीवरी के लिए निकला; ur ڈیلیوری کے لیے روانہ; bg В доставка; ar في الطريق للتوصيل
- Orders UI uses `translate.instant(\`ORDER_STATUS.${status}\`)` in `orders.component.ts`

## Testing instructions

### What to verify
Staff Orders status badge/dropdown shows a translated label for `out_for_delivery` (never the raw key `ORDER_STATUS.out_for_delivery`) in at least one non-English locale.

### How to test
1. Confirm served locales include the key:
   - `curl -s http://127.0.0.1:14202/i18n/en.json | python3 -c "import sys,json; print(json.load(sys.stdin)['ORDER_STATUS']['out_for_delivery'])"` → `Out for delivery`
   - Same for `es.json` → `En camino`; `de.json` → `Unterwegs`
2. Log in as staff, open **Orders**, find (or set) an order with status **out_for_delivery**.
3. Switch UI language to **es** (or **de**): status badge / dropdown must show **En camino** / **Unterwegs**, never the raw key `ORDER_STATUS.out_for_delivery`.
4. Optional: courier portal still shows `COURIER_ORDERS.STATUS_OUT_FOR_DELIVERY` (unchanged; already translated).
5. App HTTP smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` → `200`.
6. Optional parity: `python3 scripts/check-i18n-locale-parity.py` - `ORDER_STATUS.out_for_delivery` must not appear as missing (pre-existing `ar` gaps elsewhere are out of scope).

### Pass/fail criteria
- **Pass:** Criterion 1 returns the expected strings for en/es/de; Orders UI in es/de never shows the raw key for out-for-delivery; home returns 200.
- **Fail:** Any of en/es/de missing the key, or Orders UI still shows `ORDER_STATUS.out_for_delivery`.

## Test report

1. **Date/time (UTC):** 2026-11-30T23:31:00Z start; 2026-11-30T23:31:38Z end. Log window: ~2026-11-30T23:16Z to 23:31Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced via `./scripts/git-sync-development.sh` before rename).
3. **What was tested:** Locale key `ORDER_STATUS.out_for_delivery` in served/on-disk i18n files (en/es/de + all 10 locales); home HTTP smoke; courier key presence as optional cross-check. Staff Orders UI not exercised because criterion 1 already fails hard (key absent).
4. **Results:**
   - Criterion 1 (served locales include key): **FAIL** - `curl http://127.0.0.1:14202/i18n/en.json` (and es/de) raise `KeyError: 'out_for_delivery'`. On-disk `front/public/i18n/{ar,bg,ca,de,en,es,fr,hi,ur,zh-CN}.json` all report `MISSING` for `ORDER_STATUS.out_for_delivery`. Existing `ORDER_STATUS` keys: pending, preparing, ready, partially_delivered, delivered, paid, completed, cancelled.
   - Criterion 2-3 (Orders UI shows translated status in es/de): **FAIL** (blocked) - no key to load; raw `ORDER_STATUS.out_for_delivery` would still appear. UI login not required once locale files prove the fix is absent.
   - Criterion 4 (optional courier key): **PASS** - `COURIER_ORDERS.STATUS_OUT_FOR_DELIVERY` is `Out for delivery` / `En camino` / `Unterwegs` in en/es/de (unchanged; not the Orders dropdown key).
   - Criterion 5 (HTTP smoke): **PASS** - `curl` home → `200`.
5. **Overall:** **FAIL** - claimed implementation is not on `development` (no commit for #479; locale files never gained `ORDER_STATUS.out_for_delivery`). Coder must add the key to all 10 locale files and re-queue as UNTESTED.
6. **Product owner feedback:** The Orders status for out-for-delivery still has no translation entry, so staff will keep seeing the raw key. Courier wording already exists and can be copied. Please land the i18n change on `development` before retesting.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/i18n/en.json
   3. http://127.0.0.1:14202/i18n/es.json
   4. http://127.0.0.1:14202/i18n/de.json
8. **Relevant log excerpts:** No front/back error lines in the 15m window for this check. Evidence is the locale JSON KeyError / MISSING across all 10 files rather than container errors.

## Test report

1. **Date/time (UTC):** 2026-11-30T23:40:25Z start; 2026-11-30T23:46:12Z end. Log window: ~2026-11-30T23:39Z to 23:46Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 HAProxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced via `./scripts/git-sync-development.sh` before rename). Puppeteer via `pos-node-chrome:local` (host Chromium ProcessSingleton broken).
3. **What was tested:** Served/on-disk `ORDER_STATUS.out_for_delivery` for en/es/de (and all 10 locales); staff Orders UI in Spanish for translated out-for-delivery label (order id 58 already `out_for_delivery`); optional courier key; home HTTP smoke.
4. **Results:**
   - Criterion 1 (served locales include key): **PASS** - `curl` `/i18n/en.json` → `Out for delivery`; `es.json` → `En camino`; `de.json` → `Unterwegs`. All 10 on-disk locale files contain the key.
   - Criterion 2-3 (Orders UI shows translated status in es): **PASS** - logged in as staff, `pos_language=es`, `/staff/orders` body contains `En camino` and does not contain raw `ORDER_STATUS.out_for_delivery` (Puppeteer `RESULT PASS`; lang picker showed `ES`).
   - Criterion 4 (optional courier key): **PASS** - `COURIER_ORDERS.STATUS_OUT_FOR_DELIVERY` present in all 10 locales (aligned wording).
   - Criterion 5 (HTTP smoke): **PASS** - `curl` home → `200`.
   - Optional parity script: `ORDER_STATUS.out_for_delivery` not among missing keys; pre-existing `ar` gaps elsewhere remain out of scope.
5. **Overall:** **PASS**
6. **Product owner feedback:** Out-for-delivery now resolves to a real label in every shipped locale, and Spanish staff Orders shows "En camino" instead of the raw key. Safe to close from a translation standpoint; no further coder work needed for #479.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/i18n/en.json
   3. http://127.0.0.1:14202/i18n/es.json
   4. http://127.0.0.1:14202/i18n/de.json
   5. http://127.0.0.1:14202/login?tenant=1
   6. http://127.0.0.1:14202/dashboard
   7. http://127.0.0.1:14202/staff/orders
8. **Relevant log excerpts:**
   - pos-front: `Application bundle generation complete. [0.075 seconds] - 2026-11-30T23:39:46.972Z` (no TS/bundle errors in window).
   - pos-back during UI session: `GET /orders HTTP/1.1" 200` and `GET /orders/58/change-events HTTP/1.1" 200` (order 58 is `out_for_delivery`).
