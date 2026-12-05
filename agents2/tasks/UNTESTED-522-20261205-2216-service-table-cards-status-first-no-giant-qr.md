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
