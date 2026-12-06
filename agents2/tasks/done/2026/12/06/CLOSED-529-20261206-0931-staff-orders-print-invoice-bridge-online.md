---
## Closing summary (TOP)

- **What happened:** Staff Orders Print invoice appeared to do nothing when the LAN print bridge was online because invoice printing could stop after a thermal enqueue.
- **What was done:** Verified on `development` that `printInvoice` always opens the browser HTML invoice (optional parallel bridge receipt); popup-blocked toast and kitchen bridge-first behaviour confirmed; docs/CHANGELOG already cover #529.
- **What was tested:** Tester PASS on amvara3 (`127.0.0.1:14202`): browser invoice with bridge offline/online, popup-blocked toast, kitchen online/offline, docs note.
- **Why closed:** All acceptance criteria passed; no further product work needed.
- **Closed at (UTC):** 2026-12-06 10:43
---

# Bug: staff Orders Print invoice does nothing when print bridge is online


## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/529
- **529**

## Problem / goal
On `/staff/orders`, **Print invoice** / Factura can appear to do nothing when the LAN print bridge reports online: `printInvoice()` may enqueue a thermal receipt and return early without opening the browser HTML invoice (`window.open` + `window.print()`). Kitchen print should keep bridge-first with browser fallback; invoice must stay browser-primary.

Docs: `docs/0070-hardware-printing.md`, `docs/0017-billing-customers-factura.md`. Related history: print-jobs / bridge (#317).

**Note:** Issue comment claims a fix may already be on `development` (browser invoice always opens; thermal may still enqueue; popup-blocked toast; doc note). Coder must **verify** the live code and acceptance; finish any gaps; do not re-break kitchen bridge behaviour.

## High-level instructions for coder
- Work on **`development`**. Confirm current `OrdersComponent.printInvoice` / `printEditOrderInvoice` and `PrintBridgeService` behaviour against acceptance below.
- **Print invoice / Factura:** always open the browser invoice as primary UX; optional parallel bridge `receipt` enqueue when agent online - never skip browser on bridge success.
- Toast when the print popup is blocked.
- Keep kitchen ticket: bridge when online, browser fallback when offline.
- Align / keep clarification in `docs/0070-hardware-printing.md` if behaviour changed.
- Smoke or short Puppeteer: Edit order → Print invoice → assert print window / title / `window.open` path (or documented testid).
- If already complete on `development`, append **Testing instructions** and move task to **UNTESTED** without drive-by refactors.

## Status
- **Verified on `development` (010):** Fix already present; no code gaps. `OrdersComponent.printInvoice` optionally enqueues thermal `receipt` via `PrintBridgeService.tryEnqueue` and **always** continues to `window.open` + `window.print()` (no early return on bridge success). Popup-blocked path shows `ORDERS.PRINT_POPUP_BLOCKED`. `printKitchenTicket` still returns early on bridge success and falls back to browser when offline. Docs note in `docs/0070-hardware-printing.md`; CHANGELOG Unreleased mentions #529. i18n keys `PRINT_POPUP_BLOCKED` / `PRINT_BRIDGE_ALSO_SENT` present across locales.
- **No product code changes** in this 010 pass (verify-only handoff).

## Testing instructions
1. App up (e.g. `http://127.0.0.1:4202`). Login as staff with Orders access (demo tenant 1).
2. Open `/staff/orders`, open **Edit order** on an order with line items.
3. Click **Print invoice** (`ORDERS.PRINT_INVOICE`):
   - A new browser window/tab must open with invoice HTML title like `Invoice #<id>` (or fiscal number) and the print dialog should run (`window.print`).
   - If a LAN print agent is online, an optional success toast `ORDERS.PRINT_BRIDGE_ALSO_SENT` may appear **in addition** - the browser invoice must still open.
4. Block pop-ups for the origin, click Print invoice again: toast `ORDERS.PRINT_POPUP_BLOCKED` (error); no silent no-op.
5. **Kitchen regression:** Print kitchen from Edit order with bridge online → toast `ORDERS.PRINT_BRIDGE_SENT` and no mandatory browser kitchen window; with bridge offline → offline toast + browser kitchen fallback.
6. Confirm `docs/0070-hardware-printing.md` still states invoice is browser-primary (#529).
7. Optional smoke: `BASE_URL=http://127.0.0.1:4202 npm run test:review-order-edit --prefix front` (edit modal reachable); manual steps 3-5 remain the acceptance check for print.

## Test report

- **Date/time (UTC):** start 2026-12-06T10:39:21Z, end 2026-12-06T10:43:08Z. Log window: ~10:39-10:43 UTC.
- **Environment:** branch `development` @ `9cef325b8`; compose services `pos-front` / `pos-back` / `pos-haproxy` (amvara3 overlay publishes `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; Puppeteer Chromium headless (`tmp/test-529-print-invoice-bridge.mjs`). Real print bridge status: `agent_online=false`; online path mocked via request interception on `/print-jobs/status` + `POST /print-jobs`.
- **What was tested:** Testing instructions 1-6 (paid History order `#483` for fiscal-eligible Print invoice; Active edit for kitchen). Contrast N/A (no colour/chrome change).
- **Results:**
  - Print invoice opens browser HTML (bridge offline): **PASS** - popup title `VF-10` (fiscal number), `window.print` script present.
  - Print invoice still opens browser when bridge online (+ optional ALSO_SENT): **PASS** - title `VF-10`; toast `Also queued on the print agent.`
  - Popup blocked toast: **PASS** - `Allow pop-ups to print the invoice, then try again.`
  - Kitchen online: bridge toast, no kitchen browser window: **PASS** - `Sent to print agent (no browser dialog)`; `kitchenPopup=false`.
  - Kitchen offline: offline toast + browser kitchen: **PASS** - `Print bridge offline — using browser print`; title `Kitchen #483`.
  - Docs `0070-hardware-printing.md` invoice browser-primary (#529): **PASS** - step 6 still states browser HTML invoice + optional thermal receipt.
  - Optional `test:review-order-edit`: **SKIP** - host `npm` not installed; covered by dedicated Puppeteer above.
- **Overall:** **PASS**
- **Product owner feedback:** Staff Print invoice no longer dies silently when a print agent is online: the browser Factura/invoice still opens (fiscal title `VF-*` when VeriFactu is on), and the agent can queue a receipt in parallel. Popup blockers get a clear error toast. Kitchen stays bridge-first with a sensible browser fallback when the agent is offline.
- **URLs tested:**
  1. http://127.0.0.1:14202/login?tenant=1
  2. http://127.0.0.1:14202/dashboard
  3. http://127.0.0.1:14202/staff/orders
- **Relevant log excerpts (last section):**
  - `pos-back`: `GET /print-jobs/status` 200; fiscal invoice GETs for order 483 200 during edit/print path.
  - `pos-front`: unrelated WaiterFloor `reservationsCue` TS2339 noise from other WIP (not #529); Orders print path exercised successfully in browser.
