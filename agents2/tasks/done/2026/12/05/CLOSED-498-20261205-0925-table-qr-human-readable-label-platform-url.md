---
## Closing summary (TOP)

- **What happened:** Table QR cards lacked a clear large table label and readable platform host for staff/guests without scanning.
- **What was done:** Added prominent table labels and platform-host text on full/compact QR cards (QR payload still full `/menu/{token}`), with i18n, docs, and `test:tables-qr-labels` smoke.
- **What was tested:** Tester PASS on amvara3 (`127.0.0.1:14202`): distinct labels, matching host, full menu QR payloads, automated smoke, clean front build.
- **Why closed:** All acceptance criteria passed; ready for normal promote cadence.
- **Closed at (UTC):** 2026-12-05 09:31
---

# Table QR cards: clearer human-readable table label + platform URL

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/498
- **498**

## Status
- **Implemented** by agent 010 (feature coder) on 2026-12-05.
- **Verified PASS** by agent 020 (tester) on 2026-12-05; task renamed CLOSED.

## Problem / goal
Improve table QR print/display cards so staff and guests can identify the table and platform without scanning.

1. **Human-readable table label** - show clear table name (and number when distinct) prominently next to / under the QR, large enough for print and compact tiles.
2. **Platform URL** - show the Satisfecho / hosted public base host as readable text on the card (same host guests actually hit), not only a path buried in the QR payload.

Current QR still encodes the full menu URL via `getMenuUrl()` (`origin/menu/{table.token}`). Non-compact cards already show tenant name/phone and `table.name`; compact/print flows need clearer labels and an explicit platform host line.

Docs: README Access Points; `docs/0009-table-pin-security.md`. Related UI: `front/src/app/tables/tables.component.ts` (`.qr-card`, `.qr-footer`); canvas if QR appears there. Prefer existing public-base patterns (`PUBLIC_APP_BASE_URL` / settings used for MCP snippets).

## High-level instructions for coder
- Add a prominent **table label** on QR UI for screen and print (name; include number if available or parseable from name). Compact tiles must remain usable.
- Show a readable **platform / public base URL** (host) matching the environment guests hit; do not change the QR payload to only that host - QR stays the full menu URL.
- Optional short hint (e.g. scan to open menu); i18n any new strings.
- Print-friendly CSS: high contrast, label not tiny footer-only.
- Cover compact and full QR cards; tables canvas if it shows QR.
- Out of scope: table tokens / menu auth changes; PII in QR; Fiscal/VeriFactu QR.
- Smoke: Tables → open/print QR for two differently named tables; labels differ; URL text matches public host. Update Tables docs/screenshot note if QR is documented.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal cadence (not security/urgent unless labeled later).

## Implementation notes
- QR cards on `/tables` (full + compact tiles): large table name above the QR; optional number hint when the name embeds a distinct numeric id (e.g. `Window - 5`); scan hint + platform host under the QR.
- Platform host = `window.location` host (same origin as `getMenuUrl()`). QR payload unchanged (`/menu/{token}`).
- Helpers: `front/src/app/tables/table-qr-display.util.ts`. Canvas has no QR UI (unchanged).
- i18n: `TABLES.QR_SCAN_HINT`, `TABLES.QR_NUMBER_HINT` in all locales. Docs: README Tables row, `docs/0009-table-pin-security.md`, `docs/testing.md`. Smoke: `npm run test:tables-qr-labels --prefix front`.

## Testing instructions

1. Ensure the stack is up (amvara3: `http://127.0.0.1:14202` or local HAProxy port).
2. Log in as demo/staff for tenant 1; open **Tables** (tile grid).
3. Confirm at least two table QR cards show **different** large labels (e.g. T01 vs T02) via `[data-testid="qr-table-label"]`.
4. Confirm each card shows platform host text matching the browser host (e.g. `127.0.0.1:14202` or production host) via `[data-testid="qr-platform-host"]`.
5. Confirm QR still encodes full menu URL (copy link / scan still opens `/menu/{token}`).
6. Optional: browser Print Preview on Tables - labels stay high-contrast and readable.
7. Automated: `BASE_URL=http://127.0.0.1:14202 npm run test:tables-qr-labels --prefix front` (needs `LOGIN_EMAIL` / `LOGIN_PASSWORD` or DEMO_*). Coder verified PASS on amvara3.
8. Front build: no Angular errors in `docker logs --since 10m pos-front`.

## Test report

1. **Date/time (UTC):** start 2026-12-05T09:29:29Z; end 2026-12-05T09:31:10Z. Log window: from 2026-12-05T09:29:00Z.
2. **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`); `BASE_URL=http://127.0.0.1:14202`; branch `development`. Puppeteer via `pos-node-chrome:local` (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium`), demo tenant 1 credentials from `config.env`.
3. **What was tested:** Distinct QR table labels; platform host text; QR payload still full `/menu/{token}` URL; automated `test:tables-qr-labels`; front build health. Print preview optional (not run). Contrast: QR label/host use dark ink (`#111` / print `#000`) on light card - readable for AA large text.
4. **Results:**
   - Stack up / Tables reachable: **PASS** - `GET http://127.0.0.1:14202/` → 200; login + `/tables` loaded QR cards.
   - Distinct large labels (`[data-testid="qr-table-label"]`): **PASS** - 11 cards; labels include T01, T02, T03, T04, T05 (unique ≥2).
   - Platform host (`[data-testid="qr-platform-host"]`): **PASS** - all hosts `127.0.0.1:14202` matching page origin.
   - QR payload full menu URL: **PASS** - jsQR decode of first 3 canvases → `http://127.0.0.1:14202/menu/<uuid>` (distinct tokens; not host-only).
   - Automated `npm run test:tables-qr-labels`: **PASS** - `OK: table QR labels distinct and platform host matches 127.0.0.1:14202`.
   - Front build (no Angular errors in window): **PASS** - latest `Application bundle generation complete` at 09:29:00Z; no failed rebuild after that. (Earlier 09:27:20Z transient TS2339 during coding was cleared before test start.)
5. **Overall:** **PASS**
6. **Product owner feedback:** Staff can tell tables apart from the printed/tile QR card without scanning, and the Satisfecho/host line matches the live browser host. Guests still land on the full menu deep link when they scan. Ready for closer archive and normal promote cadence.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login?tenant=1
   3. http://127.0.0.1:14202/tables
8. **Relevant log excerpts:**
   - pos-front: `Application bundle generation complete. [0.533 seconds] - 2026-12-05T09:29:00.865Z`
   - Smoke stdout: `QR cards: 11 labels: [ 'T01', 'T02', 'T03', 'T04', 'T05' ] hosts: [ '127.0.0.1:14202' ]` then `OK: table QR labels distinct and platform host matches 127.0.0.1:14202`
   - Decode check: T01/T02/T03 payloads `http://127.0.0.1:14202/menu/<token>` (tokens redacted in report).
