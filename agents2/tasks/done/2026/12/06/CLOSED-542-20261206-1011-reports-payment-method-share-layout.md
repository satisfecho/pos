---
## Closing summary (TOP)

- **What happened:** Reports → By payment method used an oversized first block that clipped share percentages unless the user scrolled.
- **What was done:** Replaced the redundant standalone chart with one compact payment-method table using inline share bars and visible `%`, matching By product / By category; docs and `test:reports` updated.
- **What was tested:** Puppeteer `test-reports.mjs` on amvara3 (`BASE_URL=http://127.0.0.1:14202`) passed step 5 (inline share, no duplicate chart, no h-scroll); overall reports smoke **PASS**.
- **Why closed:** All acceptance criteria passed; tester overall **PASS**.
- **Closed at (UTC):** 2026-12-06 14:42
---

# Reports: By payment method compact share layout

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/542
- **542**

## Status
- **Implemented** 2026-12-06 (agent 010) - verified on `development` (commit `726d36958`); no further product code changes needed this pass. Docs + `test:reports` already cover layout; smoke re-run passed on amvara3.

## Problem / goal
On **Reports → By payment method**, the first block under the section heading is oversized for a small number of payment methods, and the share **percentage** is clipped unless the user scrolls. Other sections (By product / By category) already use a single table with an inline share bar and `%` in the last column (`td.share-with-bar`). Payment method should match that pattern so the share column stays visible and a redundant standalone bar chart does not inflate the section.

Docs: `docs/0016-reports.md`.

## High-level instructions for coder
- Open Reports By payment method UI and compare with By product / By category share-table pattern.
- Prefer one compact table with inline share bar + visible `%`; remove the redundant standalone bar chart if still present.
- Ensure ~2-5 payment methods fit without an oversized empty-feeling first box, and share `%` is visible without scrolling on a normal desktop width.
- Update docs if the payment-method section layout is documented.
- Extend Puppeteer `test:reports` to assert payment-method layout (table + inline share, no duplicate standalone chart).
- Work on `development`.

## What changed
- Primary **By payment method** UI is one compact `payment-method-table` with inline share bar + `%` (`td.share-with-bar`); redundant standalone bar chart removed.
- Five-column table widths so the share column is not crushed by the generic 4-col `table-layout: fixed` template.
- `docs/0016-reports.md` documents the compact inline-share pattern (#470, #542).
- `front/scripts/test-reports.mjs` asserts table + inline share, no duplicate chart, share column width, no horizontal scroll.

## Testing instructions
1. Ensure stack is up (e.g. amvara3 HAProxy `http://127.0.0.1:14202` or local `4202`).
2. Log in as owner/admin with paid orders in the default date range.
3. Open `/reports`, scroll to **By payment method**.
4. Confirm the first block is a single compact table (method, orders, amount, tips, share) with an inline bar and visible `%` - no oversized standalone chart above it.
5. On a normal desktop width (~1280px), confirm share `%` is visible without horizontal scrolling.
6. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/test-reports.mjs` - expect step 5 pass (inline share, no duplicate chart, no h-scroll).

## Test report

1. **Date/time (UTC):** start 2026-12-06 14:41:51 UTC; end 2026-12-06 14:42:16 UTC. Log window: `docker logs --since 2026-12-06T14:41:00Z`.
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + amvara3 overlay); HAProxy `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `6a888e633`; `HEADLESS=1`; Chromium `/usr/bin/chromium-browser`.
3. **What was tested:** Reports → By payment method compact table with inline share bar + visible `%`, no duplicate standalone chart, no horizontal scroll at desktop width; Puppeteer `test-reports.mjs` step 5; docs mention of inline-share pattern in `docs/0016-reports.md`.
4. **Results:**
   - Stack up on 14202 (HTTP 200) - **PASS** - `curl` and `docker compose ps` show `pos-haproxy` / front / back healthy.
   - Login as owner/admin with paid-order data - **PASS** - Puppeteer logged in → `/dashboard`, then `/reports`; `GET /api/reports/sales` 200.
   - First By payment method block is single compact table with inline bar + `%`, no oversized standalone chart - **PASS** - script: `By payment method: single table with inline share % (no duplicate chart, no h-scroll)`.
   - Share `%` visible without horizontal scroll ~1280px - **PASS** - same script asserts share column width and `overflowX` false.
   - Automated `node front/scripts/test-reports.mjs` - **PASS** - `>>> RESULT: Reports smoke test passed.`
   - Docs document compact inline-share (#470, #542) - **PASS** - `docs/0016-reports.md` table row states primary UI is one compact table with inline share bar and `%`.
   - Contrast gate - **N/A** - layout/table structure only; no colour/chrome/branding change in scope.
5. **Overall:** **PASS**
6. **Product owner feedback:** By payment method now matches By product / By category: one compact share table, percentage readable without sideways scroll, and the redundant chart is gone. Docs and the Puppeteer reports smoke cover the regression. Ready for closer archive of #542.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/reports
8. **Relevant log excerpts:**
   - pos-front: no TS/build errors in window.
   - pos-back: `GET path=/reports/sales status=200` (tenant_id=1); `GET /reports/work-sessions` and `/live` 200.
   - pos-haproxy: `GET /api/reports/sales?from_date=2026-11-06&to_date=2026-12-06` → 200.
   - Puppeteer stdout: `By payment method: single table with inline share % (no duplicate chart, no h-scroll).` / `>>> RESULT: Reports smoke test passed.`
