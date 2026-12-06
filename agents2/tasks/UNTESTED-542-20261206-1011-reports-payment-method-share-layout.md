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
