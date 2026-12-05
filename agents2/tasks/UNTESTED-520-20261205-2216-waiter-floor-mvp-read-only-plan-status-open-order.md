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
