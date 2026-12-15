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
