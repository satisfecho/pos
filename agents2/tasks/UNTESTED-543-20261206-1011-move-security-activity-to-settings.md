# Move Security & activity (login history) to Settings > Security

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/543
- **543**

## Status
- **Implemented** 2026-12-06 (agent 010) - verified on `development` (commit `dc747d9ed`); no further product code changes needed this pass. Docs + `test:settings-activity-audit` / `test:reports` cover placement.

## Problem / goal
**Login history / Security & activity** currently lives under **Admin → Reports → Sales & revenue**, which is for revenue analysis. Security events (failed/OK logins, staff changes, floor join/unjoin, cash/security settings) belong under **Settings → Security**. Reports should keep order-change audit and sales reports only.

Docs: `docs/0105-tenant-activity-audit.md`, `docs/0016-reports.md`.

## What changed
- Moved owner/admin login history and security activity UI (date range + category filter) from Reports into **Settings → Security**.
- Removed Security & activity from the Reports page; sales and order-change audit remain on Reports.
- Updated `docs/0105-tenant-activity-audit.md` and `docs/0016-reports.md`.
- Added `front/scripts/test-settings-activity-audit.mjs`; `test:reports` asserts Security & activity is not on Reports.
- Preserved tenant scoping and existing auth/role checks.

## Testing instructions
1. Ensure stack is up (e.g. amvara3 HAProxy `http://127.0.0.1:14202` or local `4202`).
2. Log in as owner/admin.
3. Open **Settings → Security** and confirm login history / security activity (date range + category filter) is present.
4. Open `/reports` and confirm Security & activity is not shown; sales and order-change audit remain.
5. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/test-settings-activity-audit.mjs` - expect PASS.
6. Also: same env with `node front/scripts/test-reports.mjs` - expect Reports steps pass without Security & activity block.
