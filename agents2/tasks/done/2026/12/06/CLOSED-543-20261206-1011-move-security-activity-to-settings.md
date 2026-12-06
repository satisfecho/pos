---
## Closing summary (TOP)

- **What happened:** Login history / Security & activity lived under Reports (Sales & revenue) instead of Settings.
- **What was done:** Moved owner/admin security activity UI to Settings → Security; removed it from Reports; updated docs 0105/0016 and added `test:settings-activity-audit` plus Reports regression checks.
- **What was tested:** Puppeteer `test-settings-activity-audit.mjs` and `test-reports.mjs` on amvara3 (`127.0.0.1:14202`) - both PASS; Settings shows activity, Reports does not.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 11:46
---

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

## Test report

1. **Date/time (UTC):** 2026-12-06T11:45:34Z start → 2026-12-06T11:46:12Z end. Log window: `docker logs --since 15m` (approx 11:31–11:46 UTC).
2. **Environment:** amvara3 stack via `docker-compose.yml` + `docker-compose.dev.yml` (and amvara3 overlay already running). `BASE_URL=http://127.0.0.1:14202`, `HEADLESS=1`, `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`. Branch: `development`.
3. **What was tested:** Security & activity placement on Settings → Security; absence from `/reports`; Puppeteer `test-settings-activity-audit.mjs` and `test-reports.mjs`; docs pointers in `docs/0105-tenant-activity-audit.md` and `docs/0016-reports.md`.
4. **Results:**
   - Stack responds on HAProxy 14202: **PASS** (`curl` `/` → 200).
   - Settings → Security shows login/security activity (date range + category): **PASS** (`test-settings-activity-audit.mjs`: "Settings → Security has login/security activity"; back `GET /tenant/activity-events` 200).
   - Reports does not show Security & activity; sales/order reports remain: **PASS** (`test-settings-activity-audit` + `test-reports.mjs` step 4b; `GET /reports/sales` 200).
   - Docs updated for new placement: **PASS** (0105: Settings → Security; 0016: moved note for login/security activity).
   - Contrast: **N/A** (relocation/copy only; no colour/chrome change in scope).
5. **Overall:** **PASS**
6. **Product owner feedback:** Login history now sits with other security controls under Settings, which matches how owners look for audit data. Reports stays focused on revenue and order-change audit. Automated smokes make this regression easy to catch if the block drifts back onto Reports.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login (via Puppeteer)
   3. http://127.0.0.1:14202/dashboard
   4. http://127.0.0.1:14202/settings (Security / activity audit)
   5. http://127.0.0.1:14202/reports
8. **Relevant log excerpts:**
   - `pos-front`: Application bundle generation complete (11:44:59 / 11:45:02 UTC) before tests; earlier WaiterFloor TS errors (~11:42) are unrelated to #543 and recovered.
   - `pos-back`: `GET /tenant/activity-events?from_date=…&to_date=…&limit=200` status=200 (tenant_id=1); `GET /reports/sales` status=200; `GET /tenant/settings` status=200 during Settings navigation.
   - Puppeteer: `>>> RESULT: Settings activity audit smoke passed.` / `>>> RESULT: Reports smoke test passed.` (exit 0 both).
