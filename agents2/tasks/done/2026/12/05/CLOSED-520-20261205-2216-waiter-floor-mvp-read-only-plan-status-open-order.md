---
## Closing summary (TOP)

- **What happened:** Waiter floor MVP (#520) delivered a staff read-only floor plan with status colours and one-tap open of the focused order.
- **What was done:** Code restored on `development` with #522 after prior uncommitted #520 work was lost; `/waiter` stays free of QR/setup chrome and deep-links tables to `/staff/orders` with focus params.
- **What was tested:** Official `test-waiter-floor.mjs` PASS twice on amvara3 (`127.0.0.1:14202`); DOM checks for forbidden chrome; tap → focusOrder/table navigation; status caption contrast all ≥6.37:1.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-06 00:48
---

# Waiter floor MVP - read-only plan, status, open order

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/520
- **520**
- **Parent epic:** https://github.com/satisfecho/pos/issues/519

## Status
Code restored on `development` with #522 (prior uncommitted #520 work was lost). Verify with `test:waiter-floor`. See UNTESTED-522 for service-card / no-QR details.

## Testing instructions
1. Open `/waiter` after staff login; confirm read-only plan, no QR/setup chrome.
2. Tap table → `/staff/orders` with focus params.
3. `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-waiter-floor.mjs` → PASS.

## Test report

1. **Date/time (UTC):** 2026-12-06T00:45:11Z start; finished 2026-12-06T00:47:35Z. Log window: `2026-12-06T00:45:00Z` onward.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development`; Chromium `/usr/bin/chromium-browser`; `HEADLESS=1`.
3. **What was tested:** Staff `/waiter` read-only plan (no QR/setup chrome); tap table deep-links to `/staff/orders` with focus params; official `test-waiter-floor.mjs`; SVG status caption contrast.
4. **Results:**
   - Read-only `/waiter`, no QR/add-table/save-layout/palette chrome: **PASS** - Puppeteer + DOM (`forbidden` all false); 11 table groups.
   - Tap table → `/staff/orders` with focus params: **PASS** - navigated to `http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11`.
   - `test-waiter-floor.mjs`: **PASS** (confirmed twice after clearing login CAPTCHA keys polluted by bad env).
   - Contrast (title + status fills vs caption): **PASS** - title 16.62:1; available/reserved/occupied/open_order/ready_to_serve captions all ≥6.37:1 on fills.
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiter floor MVP behaves as specified: staff see a clean read-only plan and can open the focused order with one tap. Status colours remain readable. Related card/QR polish is covered by #522.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/waiter
   4. http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11
8. **Relevant log excerpts:**
   - `POST /token?tenant_id=1` → 200 (00:47:27)
   - `GET /floors` → 200; `GET /tables/with-status` → 200 (00:47:31)
   - `GET /orders` → 200 (00:47:34)
   - `pos-front`: no TS/NG errors in window
