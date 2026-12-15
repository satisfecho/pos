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
