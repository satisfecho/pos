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
