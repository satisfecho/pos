# Waiter floor

Staff use **`/waiter`** to run the dining room during service: a live floor plan plus a side rail for the selected table, reservations, waitlist, and kitchen cues. Owners and admins still edit layout and print QR or PIN on **Tables** (`/tables`, `/tables/canvas`).

Epic: [#519](https://github.com/satisfecho/pos/issues/519). Smoke: `npm run test:waiter-floor`. Handbook: `/manual-usuario` (Waiter floor).

## At a glance

Wide screens put the **map on the left** and a **sticky side rail on the right** (~60/40). Narrow screens stack the map above the rail. Tap a table to select it; the rail then shows table detail instead of reservations and the kitchen strip. There is no QR print and no layout editor here.

![Waiter floor: canvas on the left, reservations and waitlist on the right](screenshots/waiter-floor.png)

| Area | What it is for |
|------|----------------|
| **Map** | Read-only plan: free vs occupied, covers, duration, waiter initials, payment chips. Floor tabs + Refresh stay in the day-to-day chrome. |
| **Table detail** | Covers, status, order summary, assign waiter, New order, recent history, edit lines, Pay, Free now, service run. |
| **Reservations / waitlist** | Today's near-term bookings, Seat, add-to-waitlist, Notify / Seat / Remove. Link to multi-day **Host calendar** on `/reservations?view=calendar` (#579). |
| **Kitchen strip** | Compact ready / held / open-check / payment cues (not a KDS). Links to `/kitchen` and `/bar`. |
| **Pay / Free now** | Settle an unpaid check in the shared payment dialog; close a paid session with one tap. |
| **Themes / overflow** | **⋯** holds theme, legend, zoom, Kitchen, Bar, and Tables setup. |

## Floor map

- Data comes from `GET /tables/with-status` (same positions as Tables canvas).
- Each table shows name, covers, open duration, spend when available, assigned-server initials, and payment chips.
- Pan and zoom (and last floor) are remembered in this browser per tenant and user. **Reset view** (under **⋯**) clears the saved position for the current floor.
- Optional filter: my tables vs all tables.
- Décor from canvas is visible but not selectable. See [0118-floor-decorations.md](0118-floor-decorations.md).

## Table detail

Tap a table to highlight it and fill the rail. The primary path stays on `/waiter`. **Open full orders** is the escape hatch to `/staff/orders`.

![Table detail in the side rail, including assign waiter](screenshots/waiter-floor-table-detail.png)

- **Assign waiter:** with `table:write`, choose or clear a waiter; it saves immediately (`PUT /tables/{id}/assign-waiter`) and the canvas initials update. A section-default hint appears when only a floor default applies.
- **New order:** when there is no open check, opens the staff menu for that table in a new tab so Waiter floor stays open.
- **Recent orders:** newest past orders for the table (time, status, amount, short summary). A row opens that order **on the floor** (summary, lines, total) with **Print invoice** and **Email invoice**. **Open in full orders** inside the dialog is the optional jump to `/staff/orders`. Tenant setting `waiter_floor_recent_orders_limit` (Settings → Navigation UI; default **5**, **0-20**, **0** hides) is unchanged.

![Recent order on Waiter floor: summary, print invoice, and email invoice](screenshots/waiter-floor-recent-order.png)
- **Edit order:** in-rail lines; mark **ready → delivered** on dine-in (`PUT /orders/{id}/items/{itemId}/status`). Escape or Close returns to the summary without clearing the selection.
- **Picked up:** on Take away / Home ordering (counter) orders ready for handoff, replaces dine-in Delivered (`PUT /orders/{id}/status` → `completed`). Hidden on dine-in and on courier channels (`satisfecho_delivery` / `marketplace`).
- **Service run:** optional house checklist (Done / Skip) plus guest name / allergy / VIP strip. See [0119-waiter-service-run.md](0119-waiter-service-run.md).
- **Email invoice:** search billing customers or open the guest form, then send. See [0017-billing-customers-factura.md](0017-billing-customers-factura.md).

## Reservations and waiting list

The rail starts with today's booked rows in the next 4 hours, plus 60 minutes late grace (tenant timezone). Rows show time, guest, party size, assigned table, and soon / due / late. Selecting a booking highlights its table. **Seat** (when `table_id` + `reservation:write`) calls `PUT /reservations/{id}/seat` and selects that table.

A one-line cue under the title stays visible when the panel is collapsed: none upcoming, or free-table summary plus **OK / Tight / Overbooked** vs current free capacity (snapshot, not the full reports grid). Collapse uses an icon chevron (`aria-label` / `aria-expanded`).

The same panel has a thin waitlist: **Add to waitlist**, then name, party, wait age, channels, and **Notify** / **Seat** / **Remove** when `reservation:write`. Phone shows `tel:` and WhatsApp `https://wa.me/<digits>` when a number is set. The floor queue is **same-day only** (`preferred_date` null or today in tenant TZ).

When the panel is expanded, **Host calendar (multi-day)** links to `/reservations?view=calendar` for bookings and waitlist across days (#579).

![Seat from waitlist: pick a table, then confirm](screenshots/waiter-floor-waitlist-seat.png)

**Seat** opens a small dialog that **requires a table** (prefers free tables that fit covers). Confirm calls `PUT /waiting-list/{id}/status` with `{ status: "seated", table_id }`, refreshes the queue and floor, and selects that table. **Remove** soft-deletes (`DELETE /waiting-list/{id}`). Full host tools stay on `/reservations` (list, waitlist tab, and host calendar).

## Kitchen / bar / orders strip

Collapsible cues only: ready items, held courses, open checks, payment-pending tables. Courier channels are omitted (use `/courier`). Each cue shows table + waiting age, then optional station / open-count.

This is **not** a second kitchen display. Open **Kitchen** (`/kitchen`) and **Bar** (`/bar`) from the strip header (when expanded) or from **⋯**. Do not add KDS actions on `/waiter`. See [#578](https://github.com/satisfecho/pos/issues/578).

First visit: reservations open, kitchen strip collapsed. Both collapsed keep the same rail width (headers only; the map does not jump). Prefs are tenant-scoped in `localStorage`.

## Pay and Free now

- **Pay now** appears on unpaid open orders when the user has `order:mark_paid`. Optional **Finish** when `order:update_status` + `order:mark_paid`. Both open the shared staff payment dialog (`app-order-payment-modal`) used on `/staff/orders`. Escape closes the dialog. After settle: refresh + toast.
- **Free now** appears **below New order** when the payment chip is **paid** and the session is still open. One tap calls `POST /tables/{id}/close` (`table:activate`). Hidden when already free, unpaid with an open check, or the user cannot close tables. No confirm when already paid.

![Shared payment dialog (`payment-modal`). Waiter floor Pay now opens this same dialog as `/staff/orders`.](screenshots/waiter-floor-pay.png)

## Themes and overflow

Day-to-day chrome is floor tabs + Refresh. Secondary actions live under **⋯**:

- Themes: **Night** (default), **Day**, **Grid**, **Soft room**. CSS tokens on `data-theme` (`waiter-floor-canvas`). Status colours stay the same on every theme. Changing theme does not reset pan/zoom or selection.
- Status legend, zoom +/-/reset, Kitchen, Bar.
- **Tables setup** (only with `table:write`): jump to `/tables/canvas`, not an editor on this screen.

![Overflow menu: themes, legend, zoom, Kitchen, Bar, Tables setup](screenshots/waiter-floor-overflow-themes.png)

## Surfaces

| Surface | Route | Who | Purpose |
|---------|-------|-----|---------|
| **Waiter floor** | `/waiter` | Waiter, receptionist, floor roles (and any staff who can open it) | Run service. Read-only map. |
| **Tables list** | `/tables` | Owner, admin (`table:write`); other floor roles see status-first tiles | QR print, PIN, list/tiles. Giant QR stays here. |
| **Tables canvas** | `/tables/canvas` | Owner, admin (`table:write`) | Drag layout, shape palette, décor. The only layout editor. |

The shared staff header (**Orders** / **Waiter Floor** / **Tables**) switches these routes. After login, waiter roles can land here (`staff_home_mode=waiter_floor`, or `tables_canvas` for waiter/receptionist). See [0111-staff-home-mode.md](0111-staff-home-mode.md).

`/tables` tiles hide large QR for roles without `table:write`. Owners/admins keep QR print on setup tiles.

### Implementation notes (APIs, testids, prefs)

Keep this table for coders and tests. It is not the first read.

| Topic | Detail |
|-------|--------|
| Hub | `waiter-floor-canvas` (left), `waiter-floor-side-rail` (right), `waiter-floor-hub` |
| Overflow | `waiter-floor-overflow`, menu `waiter-floor-overflow-menu`, setup jump `waiter-floor-setup-link` |
| Table detail | `waiter-floor-table-detail`, assign `waiter-floor-assign-waiter`, New order `waiter-floor-new-order`, recent `waiter-floor-recent-orders`, recent dialog `waiter-floor-recent-order-modal` (print `waiter-floor-recent-order-print`, email `waiter-floor-recent-order-email`, full orders `waiter-floor-recent-order-open-full`), edit `waiter-floor-edit-order`, Pay `waiter-floor-pay`, Finish `waiter-floor-finish-pay`, Free now `waiter-floor-free-now`, Picked up `waiter-floor-picked-up` |
| Reservations | `waiter-floor-reservations`, cue `waiter-floor-reservations-cue`, Seat `PUT /reservations/{id}/seat` |
| Waitlist | `waiter-floor-waitlist`, add `waiter-floor-add-waitlist`, seat modal `waiter-floor-wl-seat-modal`, host calendar link `waiter-floor-host-calendar-link` → `/reservations?view=calendar` |
| Host calendar (#579) | `/reservations?view=calendar` → `host-stand-calendar`, grid `host-cal-grid`, day `host-cal-day-YYYY-MM-DD`; API `GET /reservations/host-calendar?from_date=&to_date=` |
| Strip | `waiter-floor-orders-strip`; cue table `waiter-floor-strip-cue-table`, age `waiter-floor-strip-cue-waiting` |
| Pay dialog | `payment-modal` (`app-order-payment-modal`) |
| Panel prefs | `waiter-floor.panels.v1.t{tenant}.u{user\|anon}` (`WaiterFloorViewPreferenceService`) |
| Pan/zoom | `waiter-floor.view.v1.t{tenant}.u{user\|anon}.f{floor}` (debounced; flushed on leave) |
| Theme | `waiter-floor.theme.v1.t{tenant}.u{user\|anon}` |
| Toast | Global `StaffToastService` (`staff-toast`); short i18n, no raw API JSON |

### Who edits layout (#580)

Owners and admins edit the floor on **Tables canvas** and print QR / PIN from **Tables**. Waiter floor never shows layout drag, add-table, save-layout, shape palette, or QR print chrome. Décor from canvas is visible on `/waiter` but not selectable (`pointer-events: none`).

### Shared staff POS header (#526)

Orders, Waiter floor, Tables list, and Tables canvas share `app-staff-pos-page-header`. Smoke: `npm run test:staff-pos-header-alignment --prefix front`.

## Out of scope (not shipped)

Checked 2026-12-13 against code.

| Deferred item | What exists today | Tracking |
|---------------|-------------------|----------|
| Replacing kitchen or bar display | Strip is cues only, with links to `/kitchen` and `/bar`. | [#578](https://github.com/satisfecho/pos/issues/578) |
| SMS paging for waitlist notify | Thin add/list/notify/seat remains WhatsApp and/or email. Multi-day **Host calendar** shipped on `/reservations?view=calendar` (#579). SMS paging stays backlog (legacy vs WhatsApp/email). | Deferred product backlog |
| Redesigning owner tables setup | Layout, QR, PIN, décor stay on `/tables` and `/tables/canvas`. | [#580](https://github.com/satisfecho/pos/issues/580) |

## Issue map

| Issue | Priority | Slice |
|-------|----------|--------|
| [#519](https://github.com/satisfecho/pos/issues/519) | Epic | Tracking |
| [#520](https://github.com/satisfecho/pos/issues/520) | P1 | Waiter floor MVP |
| [#521](https://github.com/satisfecho/pos/issues/521) | P1 | Upcoming reservations |
| [#522](https://github.com/satisfecho/pos/issues/522) | P1 | Service cards / no giant QR |
| [#523](https://github.com/satisfecho/pos/issues/523) | P2 | Waiter default home |
| [#528](https://github.com/satisfecho/pos/issues/528) | P1 | Hub: collapsible panels + table detail |
| [#530](https://github.com/satisfecho/pos/issues/530) | P2 | Remember pan/zoom (+ last floor) |
| [#531](https://github.com/satisfecho/pos/issues/531) | P2 | Floor themes + overflow chrome |
| [#539](https://github.com/satisfecho/pos/issues/539) | P1 | Left canvas + right dual collapsible panels |
| [#545](https://github.com/satisfecho/pos/issues/545) | P1 | Sticky ~60/40 canvas/rail |
| [#546](https://github.com/satisfecho/pos/issues/546) | P2 | Strip cues: waiting time + table |
| [#547](https://github.com/satisfecho/pos/issues/547) | P2 | New order + recent history |
| [#645](https://github.com/satisfecho/pos/issues/645) | P2 | Recent order dialog: print + email invoice on the floor |
| [#548](https://github.com/satisfecho/pos/issues/548) | P2 | Edit-order + Delivered |
| [#550](https://github.com/satisfecho/pos/issues/550) | P2 | Icon collapse + reservations cues |
| [#551](https://github.com/satisfecho/pos/issues/551) | P2 | Waitlist in Reservations |
| [#554](https://github.com/satisfecho/pos/issues/554) | P2 | Picked up for takeaway / counter |
| [#555](https://github.com/satisfecho/pos/issues/555) | P2 | Service run checklist |
| [#558](https://github.com/satisfecho/pos/issues/558) | P2 | Waitlist phone, WhatsApp, Remove |
| [#559](https://github.com/satisfecho/pos/issues/559) | P2 | Pay dialog |
| [#560](https://github.com/satisfecho/pos/issues/560) | P2 | Assign waiter |
| [#561](https://github.com/satisfecho/pos/issues/561) | P1 | Waitlist Seat must pick table |
| [#562](https://github.com/satisfecho/pos/issues/562) | P2 | Email invoice search + guest form |
| [#563](https://github.com/satisfecho/pos/issues/563) | P2 | Global compact staff toast |
| [#564](https://github.com/satisfecho/pos/issues/564) | P2 | Free now on paid table |
| [#580](https://github.com/satisfecho/pos/issues/580) | P2 | Keep layout/QR on `/tables*` |

## Global staff toast (#563)

Staff success/error uses one compact corner toast on the staff shell (`app-staff-toast`, `data-testid="staff-toast"`).

- **Service:** `StaffToastService` (`front/src/app/services/staff-toast.service.ts`) - replace-in-place, auto-dismiss ~3.5s, message capped (no raw JSON dumps).
- **Do not** add new per-page `.toast` CSS. Inject `StaffToastService` and call `success` / `error` / `show`.
- Waiter floor waitlist **Remove** / **Notify** / **Seat** use the global toast. Seat form validation stays inline in the seat dialog.

## Related

- Floor decorations: [0118-floor-decorations.md](0118-floor-decorations.md) ([#524](https://github.com/satisfecho/pos/issues/524)).
- Service run: [0119-waiter-service-run.md](0119-waiter-service-run.md) ([#555](https://github.com/satisfecho/pos/issues/555)).
- Billing / email invoice: [0017-billing-customers-factura.md](0017-billing-customers-factura.md) ([#562](https://github.com/satisfecho/pos/issues/562)).
- Staff home mode: [0111-staff-home-mode.md](0111-staff-home-mode.md) ([#523](https://github.com/satisfecho/pos/issues/523)).
- Screenshots: [screenshots/README.md](screenshots/README.md). Recapture: `npm run capture-waiter-floor --prefix front`.
