---
## Closing summary (TOP)

- **What happened:** Recent-order rows on `/waiter` sent staff to full orders; they need the check, print, and email invoice without leaving the floor.
- **What was done:** Primary click opens an in-place dialog (id, time, status, lines, total) with Print invoice (shared staff invoice, fiscal issue in test/live), Email invoice (existing floor modal), and optional Open in full orders. The history limit is unchanged.
- **What was tested:** Tester PASS: dialog stays on `/waiter` (order #997), email Escape stacking, fiscal print VF-16, full-orders focus, Puppeteer exit 0, unit 3/3, front compile, handbook/i18n/contrast.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS and Delivery complete.
- **Closed at (UTC):** 2026-12-15 13:03
---

# Waiter floor: recent order popover with print and email invoice

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/645
- **645**

## Problem / goal
On `/waiter`, table detail **Recent orders** rows are clickable but navigate away to full staff orders (`openRecentOrder` → `/staff/orders` with `focusOrder`). Staff want to stay on the floor: primary click opens an in-place **popover or modal** with that historical order’s summary, plus **Print** and **Email invoice** actions, then close and remain on the waiter floor table detail.

Related shipped context: recent-orders list + limit (#547), floor email-invoice flow (#549 / #562). Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Work on **`development`**. Implement in the waiter floor table detail recent-orders block (`waiter-floor-recent-orders` / `openRecentOrder` in `front/src/app/tables/waiter-floor.component.ts`); do not invent a second invoice format.
- Change primary click on a recent-order row to open an on-floor popover/modal (no forced navigation). Show enough detail to confirm the check (order id, time, status, lines or clear summary, total).
- From the overlay: **Print** (reuse staff Orders print path if one exists) and **Email invoice** (reuse existing floor `openEmailInvoiceModal` / send API and guest/customer pick flow). Keep tenant scoping and permissions aligned with current invoice print/email rules.
- Optional: secondary link “Open in full orders” for deep edit; keep `waiter_floor_recent_orders_limit` behavior unchanged.
- i18n for new copy in all locale files; prefer Puppeteer or unit coverage for open → print/email entry points. Update `docs/0116-waiter-floor-design.md` briefly if the UX description changes.
- After tester PASS and closer CLOSED, promote follows normal `development` to night/`master` rules (not security-urgent unless labeled).

## Status

Implemented on `development`. Recent-order rows on `/waiter` open an in-place dialog (id, time, status, lines, total) with **Print invoice** (shared staff invoice HTML, including fiscal issue when the tenant is in test/live) and **Email invoice** (existing floor modal). **Open in full orders** is the optional deep link. `waiter_floor_recent_orders_limit` is unchanged. Primary click no longer navigates away.

**Delivery:** complete

## Testing instructions

1. App up (local HAProxy). Log in as staff who can open `/waiter` (demo tenant is enough).
2. Open `/waiter`, select a table that has past orders (limit &gt; 0). Click a row under **Recent orders**.
3. Expect a dialog on `/waiter` (`data-testid="waiter-floor-recent-order-modal"`) with order id, time, status, lines, total, **Print invoice** (`waiter-floor-recent-order-print`), **Email invoice** (`waiter-floor-recent-order-email`). URL stays `/waiter`.
4. **Email invoice** opens the existing floor email dialog (`waiter-floor-email-invoice-modal`) on top; Escape closes only that dialog and leaves the recent-order dialog. Close returns to the table detail, still on `/waiter`.
5. **Print invoice** opens the same browser invoice as staff Orders (popup). When fiscal mode is test/live it issues the fiscal invoice first, same as Orders. Do not expect a second invoice layout.
6. **Open in full orders** (when the role can open staff orders) goes to `/staff/orders` with `focusOrder` for that order. The history limit setting is unchanged.
7. Puppeteer (needs Node + Chrome on the runner): `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-waiter-floor.mjs` — asserts the dialog, email entry, and staying on `/waiter` when a recent row exists (soft-skip if the tenant has no past rows). Unit: `front/src/app/services/order-invoice-print.service.spec.ts` (shared invoice HTML).
8. Front compile: `docker logs --since 10m pos-front` shows `Application bundle generation complete` and no `TS`/`NG` errors.

Docs and images the tester should gate (current UX, not the old “click leaves the floor” behavior):

- `docs/0116-waiter-floor-design.md`
- `docs/screenshots/waiter-floor-recent-order.png`
- `docs/screenshots/README.md`
- `front/public/manual-usuario/content/en.html`
- `front/public/manual-usuario/content/es.html`
- `front/public/manual-usuario/img/waiter-floor-recent-order.png`
- i18n keys `WAITER_FLOOR.RECENT_ORDER_TITLE`, `RECENT_ORDER_OPEN_FULL`, `RECENT_ORDER_NO_LINES` in `front/public/i18n/*.json`

## Test report

1. **Date/time (UTC):** started 2026-12-15T12:54:28Z, finished 2026-12-15T13:01:21Z. Log window `docker logs --since 12m` at finish (front compile success from 2026-12-15T12:50:15Z; fiscal issue at 2026-12-15T13:00:17Z).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`. HAProxy `127.0.0.1:14202`. Branch `development` @ `0dc58a8c6`. Puppeteer and Karma ran in a throwaway `node:22.23.4-bookworm-slim` container (`--network host`, Chromium 156) because the host has Chromium and the `pos-front` container has Node, and neither side has both.
3. **What was tested:** recent-order row on `/waiter` opens an in-place dialog (id, time, status, lines, total) with Print invoice and Email invoice; Escape on the email dialog leaves the recent-order dialog; close stays on `/waiter`; Print uses the shared staff invoice and issues a fiscal invoice when mode is test/live; Open in full orders goes to `/staff/orders?focusOrder=`; history limit unchanged in code/docs; Puppeteer `front/scripts/test-waiter-floor.mjs`; unit `order-invoice-print.service.spec.ts`; front compile; handbook/screenshot/i18n gate; dialog contrast.
4. **Results:**
   - Dialog on `/waiter` with id, time, status, lines, total, Print, Email — **PASS**. Order #997, meta `12/13/26, 10:59 PM · Delivered · 8.00`, lines Tecate Light and Tecate Roja, path `/waiter`.
   - Email invoice stacks `waiter-floor-email-invoice-modal`; Escape closes only that dialog; Close returns to table detail on `/waiter` — **PASS**. `test-waiter-floor.mjs`: `Recent order popover print/email entry OK (#645)`.
   - Print invoice is the shared staff invoice; fiscal test mode issues first — **PASS**. Popup had `table`, `.invoice-oss`, `.total-row`, fiscal number VF-16 and the VeriFactu test/sandbox line. `POST /api/orders/997/fiscal-invoice/issue` **200**.
   - Open in full orders — **PASS**. Landed on `http://127.0.0.1:14202/staff/orders?focusOrder=997&table=9`.
   - `waiter_floor_recent_orders_limit` unchanged — **PASS**. Docs still say default 5, range 0–20; no limit-behavior change in this slice.
   - Puppeteer waiter floor — **PASS** (exit 0). Unit spec — **PASS** (`TOTAL: 3 SUCCESS`).
   - Front compile — **PASS**. Latest dev bundles `Application bundle generation complete` (last at 2026-12-15T12:53:11Z). No `TS`/`NG` errors after 12:50Z. Earlier `TS2339` lines at 12:44Z were mid-edit and were followed by successful bundles.
   - Docs / handbook / screenshots — **PASS**. `docs/0116-waiter-floor-design.md` describes the on-floor dialog. Both PNGs (30,456 bytes) show Order #1024, lines, Print invoice, Email invoice, Open in full orders, Close; subject visible; no tokens or live guest PII. EN and ES handbook copy matches that UX. i18n keys present and non-empty in all 10 `front/public/i18n/*.json` locales.
   - Contrast — **PASS**. Dialog uses `--color-surface` `#FFFFFF` / `--color-text` `#1C1917` (17.49:1) and `--color-text-muted` `#78716C` (4.80:1). Secondary buttons use `--color-text` on `--color-subtle` `#FAF9F7` (16.62:1). Muted-on-subtle 4.56:1. All at or above WCAG AA 4.5:1.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** A past check opens on the waiter floor instead of sending staff to Orders. Print invoice issues the fiscal document when the tenant is in test mode, then shows the same invoice Orders uses; Email invoice sits on top of that dialog and Escape leaves the check open. The only way off the floor is Open in full orders, which lands on that order.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/login?tenant=1`
   2. `http://127.0.0.1:14202/waiter`
   3. `http://127.0.0.1:14202/staff/orders?focusOrder=997&table=9`
   4. Print popup (shared invoice HTML for order 997, fiscal VF-16)
   5. `POST http://127.0.0.1:14202/api/orders/997/fiscal-invoice/issue`
9. **Relevant log excerpts:**

```
BASE_URL: http://127.0.0.1:14202
   Recent order popover print/email entry OK (#645)
PASS: Waiter floor hub - collapse toggles, table select stays on /waiter, ...
DIALOG {"path":"/waiter","title":"Order #997","meta":"12/13/26, 10:59 PM·Delivered·8.00","lines":["1× Tecate Light4.00","1× Tecate Roja4.00"],"href":"/staff/orders?focusOrder=997&table=9"}
INVOICE {"hasTable":true,"hasOss":true,"hasTotalRow":true,"fiscalHits":[{"url":"http://127.0.0.1:14202/api/orders/997/fiscal-invoice/issue","status":200,"method":"POST"}]}
OPEN_FULL http://127.0.0.1:14202/staff/orders?focusOrder=997&table=9
PASS supplemental print + open-full
Chrome Headless 156.0.0.0 (Linux 0.0.0): Executed 3 of 3 SUCCESS
TOTAL: 3 SUCCESS
Application bundle generation complete. [1.195 seconds] - 2026-12-15T12:53:11.166Z
INFO:     172.23.0.7:34390 - "POST /orders/997/fiscal-invoice/issue HTTP/1.1" 200 OK
```

