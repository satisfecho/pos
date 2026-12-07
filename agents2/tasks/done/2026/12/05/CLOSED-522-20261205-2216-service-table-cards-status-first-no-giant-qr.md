---
## Closing summary (TOP)

- **What happened:** Service table cards on Waiter floor / service tiles were QR-heavy instead of status-first for run-of-house use.
- **What was done:** Waiter floor and service tiles show status-coloured tables (covers, timer, payment, server) with no giant QR; owner `/tables` QR print chrome stays behind setup permissions.
- **What was tested:** PASS on amvara3 `:14202` - waiter-floor, service-table-cards-no-giant-qr, tables-qr-labels smokes; tap → staff orders; front TS/NG clean.
- **Why closed:** All acceptance criteria passed; optional waiter-role `/tables` tile check left as follow-up only.
- **Closed at (UTC):** 2026-12-06 00:57
---

# Service table cards - status first, no giant QR

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/522
- **522**
- **Parent epic:** https://github.com/satisfecho/pos/issues/519
- **Complements:** https://github.com/satisfecho/pos/issues/520 (Waiter floor MVP)

## Status
Implemented on `development` (pending committer). FEAT file was missing from `agents2/tasks/` (001 left it only under `/tmp`); restored → WIP → UNTESTED. Also restored lost uncommitted `/waiter` MVP from concurrent #520 work so service cards have a real Waiter floor surface.

## Problem / goal
On the **service** surface, table cards prioritise operational status. Large QR / print chrome belongs in setup/print flows, not the waiter run screen. Design: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Service cards (Waiter floor and any service list/grid): compact status hierarchy (name, state colour, covers, timer, spend, server).
- Do **not** show large QR codes on the Waiter floor. If a compact code affordance is needed later, keep it optional and small (or link out to print/setup).
- Owner/admin QR print and PIN tools remain available in setup paths; do not remove those flows.
- Out of scope: full redesign of owner tables setup unless a tiny shared card component helps both service and setup.
- Accept: Waiter floor visuals have no large QR dominating the card; status stays readable on tablet/handheld; QR print still works from setup.
- Prefer landing with or immediately after #520 so MVP cards are status-first from day one. Work on **`development`**.

## Implementation notes
- `/waiter` (`WaiterFloorComponent`): status-coloured SVG tables (covers, open duration, payment chip, server initials); no QR; tap → `/staff/orders`.
- `/tables` tiles: large QR gated behind `canShowTableQrPrintChrome()` (`table:write` / owner-admin). Waiter/receptionist tiles use `table-tile-inner--service` (status-first, no giant QR).
- Nav: sidebar **Waiter floor**, staff POS toolbar, links from Tables list/canvas.
- Smokes: `test:waiter-floor`, `test:service-table-cards`; existing `test:tables-qr-labels` still PASS for owner setup.

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` or `4202`).
2. Login as owner/admin (tenant 1). Open `/waiter`: status-coloured tables; **no** QR cards / print chrome / Add Table / Save Layout.
3. Tap a table → `/staff/orders` with `focusOrder` or `focusTableId` (may settle to `?table=`).
4. Open `/tables` (tiles) as owner/admin: QR print cards still present (`data-testid="table-qr-card"`).
5. Optional: login as waiter/receptionist → `/tables` tiles should use `data-testid="table-tile-service"` and show **no** `table-qr-card`.
6. Smokes (PASS on amvara3 `:14202`):
   - `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-waiter-floor.mjs`
   - `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-service-table-cards-no-giant-qr.mjs`
   - `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser HEADLESS=1 node front/scripts/test-tables-qr-labels.mjs`
7. Front logs: no TS/NG errors (`docker logs --since 10m pos-front`).

## Test report

- **Date/time (UTC):** 2026-12-06T00:55:46Z start → 2026-12-06T00:57:04Z end
- **Log window:** ~2026-12-06T00:55:00Z – 2026-12-06T00:57:00Z
- **Environment:** amvara3 Docker (`docker-compose.yml` + `docker-compose.dev.yml` + amvara3 overlay); HAProxy `127.0.0.1:14202`; branch `development`
- **BASE_URL:** `http://127.0.0.1:14202`
- **What was tested:** Waiter floor status-first cards (no giant QR / no setup chrome); tap → staff orders; owner `/tables` QR print cards retained; smokes `test-waiter-floor`, `test-service-table-cards-no-giant-qr`, `test-tables-qr-labels`; front TS/NG clean; contrast of status fills vs table labels

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| App up on `:14202` | PASS | `curl` → HTTP 200 |
| `/waiter` status tables, no QR / Add Table / Save Layout | PASS | Smoke + browser: `qrCount=0`, `anyGiantQr=false`, `addTableOrSave=false`; 11 SVG tables with `data-op-status` |
| Tap table → `/staff/orders` with focus | PASS | `test-waiter-floor.mjs`: after URL `http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11` |
| Owner `/tables` still has QR print cards | PASS | `test-service-table-cards` + browser: 11× `data-testid="table-qr-card"`; `test-tables-qr-labels` OK |
| Optional waiter/receptionist service tiles | SKIP | Not run (optional); owner path covered |
| Smoke `test-waiter-floor` | PASS | exit 0 |
| Smoke `test-service-table-cards` | PASS | exit 0; "Service Waiter floor has no giant QR; setup path checked." |
| Smoke `test-tables-qr-labels` | PASS | exit 0; 11 QR cards, labels T01–T05 sample OK |
| Front logs no TS/NG errors | PASS | `docker logs --since 10m pos-front`: no TS/NG / bundle failure in window (prior clean rebuild 00:38Z) |
| Contrast (status colours) | PASS | Dark op fills (`#374151`/`#92400e`/`#065f46`/`#1e40af`/`#5b21b6`) with light SVG text (`#f9fafb` / reserved `#fef3c7`); labels readable on screenshot `tmp/522-waiter-floor.png` |

- **Overall:** **PASS**
- **Product owner feedback:** Waiter floor now reads as a service run screen: coloured tables with covers/timers/payment chips and no QR clutter. Owner setup still keeps print/QR cards on `/tables`, so print workflows are intact. Ready for closer archive; optional waiter-role tile check can be a follow-up if needed.
- **URLs tested:**
  1. `http://127.0.0.1:14202/login?tenant=1`
  2. `http://127.0.0.1:14202/dashboard`
  3. `http://127.0.0.1:14202/waiter`
  4. `http://127.0.0.1:14202/staff/orders?focusOrder=445&table=11`
  5. `http://127.0.0.1:14202/tables`

### Relevant log excerpts

```
pos-front: Application bundle generation complete. [1.110 seconds] - 2026-12-06T00:38:32.569Z
pos-back: GET /floors status=200 tenant_id=1 user=ralf@roeber.de
pos-back: GET /tables/with-status status=200 tenant_id=1
pos-back: GET /tables status=200 tenant_id=1
smokes: PASS waiter-floor; PASS service-table-cards; PASS tables-qr-labels
```
