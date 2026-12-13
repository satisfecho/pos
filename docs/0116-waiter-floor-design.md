# Waiter floor (pantalla de waiter)

**Status:** MVP + service cards + upcoming reservations + hub panels + left/right shell + pan/zoom memory + floor themes / overflow chrome (`/waiter`, issues [#520](https://github.com/satisfecho/pos/issues/520) / [#521](https://github.com/satisfecho/pos/issues/521) / [#522](https://github.com/satisfecho/pos/issues/522) / [#528](https://github.com/satisfecho/pos/issues/528) / [#530](https://github.com/satisfecho/pos/issues/530) / [#531](https://github.com/satisfecho/pos/issues/531) / [#539](https://github.com/satisfecho/pos/issues/539) / [#547](https://github.com/satisfecho/pos/issues/547) / [#559](https://github.com/satisfecho/pos/issues/559) / [#560](https://github.com/satisfecho/pos/issues/560) / [#564](https://github.com/satisfecho/pos/issues/564))  
**GitHub:** epic [#519](https://github.com/satisfecho/pos/issues/519); [#520](https://github.com/satisfecho/pos/issues/520), [#521](https://github.com/satisfecho/pos/issues/521), [#522](https://github.com/satisfecho/pos/issues/522), [#523](https://github.com/satisfecho/pos/issues/523), [#528](https://github.com/satisfecho/pos/issues/528), [#530](https://github.com/satisfecho/pos/issues/530), [#531](https://github.com/satisfecho/pos/issues/531), [#539](https://github.com/satisfecho/pos/issues/539), [#547](https://github.com/satisfecho/pos/issues/547), [#560](https://github.com/satisfecho/pos/issues/560), [#564](https://github.com/satisfecho/pos/issues/564)

Staff screen for running the dining room during service. Layout edit and QR print stay in tables setup for owners and admins.

**Shipped:** route `/waiter` (sidebar **Waiter floor**), read-only SVG plan from `GET /tables/with-status`, status colours + covers + open duration + waiter initials + payment chips. **Assign waiter (#560):** table detail shows a compact waiter select when the user has `table:write`; choose or clear calls `PUT /tables/{id}/assign-waiter` immediately (no Save), toasts success/error, and updates the floor initials chip plus detail without a full reload; optional section-default hint when only a floor default applies. **Floor themes + chrome declutter (#531):** selectable canvas themes (**Night**, **Day**, **Grid**, **Soft room**) via CSS tokens on `data-theme` (`waiter-floor-canvas`); preference in `localStorage` (`waiter-floor.theme.v1.t{tenant}.u{user|anon}`), default **Night**; day-to-day chrome keeps floor tabs + Refresh; secondary actions (theme picker, status legend, zoom +/-/reset, Tables setup link) live under the overflow **⋯** control (`data-testid="waiter-floor-overflow"`). Theme changes do not reset pan/zoom or selection; status colours stay dominant on every theme. **Service run (#555):** optional tenant checklist on table detail (`docs/0119-waiter-service-run.md`) with Done/Skip audit, guest name / allergy / VIP strip. **Layout (#539, #545):** wide viewports use **left canvas** (`data-testid="waiter-floor-canvas"`) + **right side rail** (`data-testid="waiter-floor-side-rail"`) with two stacked collapsible sections on a **sticky ~60/40** grid (collapse only changes rail content, not column widths); narrow viewports stack map above the rail. **Table tap** selects the table on `/waiter` and shows an in-place **table detail** panel in the side rail (name, covers, duration, status, order line summary); primary path stays on Waiter floor; secondary **Open full orders** links to `/staff/orders`. **New order + recent history (#547):** when the selected table has no open order, a primary **New order** button (`data-testid="waiter-floor-new-order"`) opens the existing staff-menu create flow in a new tab (same as Tables / Orders) so `/waiter` stays open; below the open-order block (or alone if none), a **Recent orders** list (`data-testid="waiter-floor-recent-orders"`) shows the newest past orders for that table (time, status, amount, short line summary); tap opens `/staff/orders` focused on that order. Tenant setting `waiter_floor_recent_orders_limit` (Settings → Navigation UI; default **5**, clamp **0-20**, **0** hides history). **Free now (#564):** when the payment chip is **paid** and the table session is still open, a **Free now** button (`data-testid="waiter-floor-free-now"`) appears **below New order**; one tap calls `POST /tables/{id}/close` (`table:activate`), toasts via the global staff toast, and refreshes the floor so the table shows free. Hidden when already free, unpaid with an open check (Pay first), or the user lacks close permission. No confirm when already paid. Paid linked orders do not keep the open-check detail panel so New order + Free now stay visible. **Edit order (#548):** from table detail (or a strip ready/held/open-check cue) open a compact in-rail editor (`data-testid="waiter-floor-edit-order"`) to view lines and mark **ready → delivered** via existing `PUT /orders/{id}/items/{itemId}/status` (`order:item_status`); Escape/Close returns to table detail without clearing selection; toast on success/failure. Not full POS pay/split. **Pay (#559):** table detail (and edit panel) show **Pay now** (`data-testid="waiter-floor-pay"`) when the open order is unpaid and the user has `order:mark_paid`; optional **Finish** (`data-testid="waiter-floor-finish-pay"`) when `order:update_status` + `order:mark_paid`. Opens the shared staff payment dialog (`app-order-payment-modal`, `data-testid="payment-modal"`) - same mark-paid / finish / tips / partial APIs as `/staff/orders`. Payment strip cues also open Pay when payable. After settle: refresh floor + toast; Escape closes the dialog. **Takeaway Picked up (#554):** on Take away / Home ordering (counter) orders that are ready for guest handoff, table detail and the edit panel show **Picked up** (`data-testid="waiter-floor-picked-up"`) instead of dine-in Delivered; one tap calls `PUT /orders/{id}/status` with `completed` (same path as staff Orders; remaps active lines to delivered; toast on success or strict-must-pay / permission errors). Hidden on normal dine-in tables and on `satisfecho_delivery` / `marketplace` (courier portal keeps `picked_up` → `out_for_delivery`). **Upcoming reservations** (`data-testid="waiter-floor-reservations"`): today's booked rows in the next 4 hours plus 60 minutes late grace (tenant timezone); soon/due/late; select highlights assigned table; **Seat** (when `table_id` + `reservation:write`) calls `PUT /reservations/{id}/seat` then selects that table on `/waiter`. **Collapse controls (#550):** icon chevrons with `aria-label` / `aria-expanded` (not text Collapse/Expand) on reservations and kitchen/orders toggles. **Reservations cue (#550):** one-line under the title (`data-testid="waiter-floor-reservations-cue"`) always visible (including when collapsed) - empty window shows a compact “none upcoming”; with upcoming rows, free/usable table names/count plus a simple **OK / Tight / Overbooked** hint comparing current free tables/seats to demand in that window (snapshot, not the full reports overbooking grid). Collapsible **kitchen / bar / orders** panel (`data-testid="waiter-floor-orders-strip"`): compact ready / held / open-check / payment cues from `GET /orders` + table payment status (not a full KDS); each cue shows table + waiting age (#546). Collapse prefs are tenant-scoped in `localStorage` via `WaiterFloorViewPreferenceService` (`waiter-floor.panels.v1.t{tenant}.u{user|anon}`); first visit defaults to reservations open and kitchen/orders collapsed; both collapsed shrinks the rail to a thin header strip so the map stays large. Legacy unscoped keys are migrated once. **Pan/zoom** (and last floor when multi-floor) remembered per browser (`waiter-floor.view.v1.t{tenant}.u{user|anon}.f{floor}`), scoped by `tenant_id` + optional `user_id`; debounced on change and flushed on leave. **Reset view** clears the saved position for the current floor and returns to zoom 1 / pan 0,0. While a table is selected, reservations + strip hide (detail takes the rail); deselect restores them. No QR on Waiter floor. `/tables` tiles hide large QR for roles without `table:write` (status-first service tiles); owners/admins keep QR print on setup tiles. Smoke: `npm run test:waiter-floor`.

## Features

### Floor at a glance

- Read-only floor plan (existing table positions and floors).
- Clear free vs occupied (and payment / awaiting states when available).
- On each table: name, covers, open duration, spend when available, assigned server cue.
- Floor / area switcher; pan and zoom when useful on tablet or handheld.
- Pan/zoom (and last floor) restored on return to `/waiter` for the same tenant/user in that browser; Reset clears the saved view for the current floor (#530).
- Selectable floor themes (Night / Day / Grid / Soft room) for dining-room atmosphere; status colours unchanged (#531).
- Overflow **⋯** holds theme, legend, zoom buttons, and Tables setup; map stays clear during service (#531).
- Optional filter: my tables vs all tables.

### Open and start orders

- Tap a free or occupied table to **select** it on Waiter floor (highlight + table detail panel).
- Table detail shows covers, open duration, status, and a short order/line summary when an active check exists.
- **Assign waiter (#560):** with `table:write`, a compact select assigns or clears the table waiter instantly (`PUT /tables/{id}/assign-waiter`); toast + canvas initials refresh; section-default hint when unassigned but floor default exists. Hidden without assign permission (readonly name only).
- **New order (#547):** when there is no open order, primary **New order** opens the staff menu for that table in a new tab (existing create-order-for-table flow); Waiter floor stays open.
- **Free now (#564):** when payment is **paid** and the session is still open, **Free now** under New order closes the table via `POST /tables/{id}/close` (same as Tables); toast + floor refresh; no confirm when paid. Hidden if free, unpaid open check, or missing `table:activate`.
- **Recent orders (#547):** below the open-order block (or alone if none), list the newest past orders for that table. Tenant setting `waiter_floor_recent_orders_limit` (default 5, 0-20; 0 hides). Each row: time, status, amount, short summary; tap opens `/staff/orders` focused on that order.
- **Edit order** opens an in-rail editor: full line list, per-item **Delivered** for `ready` lines on dine-in (same `order:item_status` API as staff Orders), optional **Deliver all ready**. Escape or Close returns to the summary; table selection stays.
- **Takeaway / counter (#554):** when the order is on a Take away (or equivalent) table and ready for handoff, show **Picked up** on table detail and in the editor (not on normal dine-in). One tap completes via `PUT /orders/{id}/status` → `completed` (`order:update_status`), same as staff Orders; clears ready cues after refresh. Courier delivery handoff stays on `/courier`.
- Strip ready / held / open-check cues select the table and open the same editor.
- **Pay (#559):** unpaid open order + `order:mark_paid` shows **Pay now** on table detail (and edit panel); **Finish** when finish permissions match Orders. Shared payment dialog settles via existing mark-paid / finish APIs; payment strip cue opens the same dialog. Split-bill remains available inside that dialog; deep editing still via **Open full orders**.
- Primary path stays on `/waiter`. Secondary **Open full orders** opens `/staff/orders` for add-items / full editing.
- No layout drag, shape palette, or other setup controls on this screen.

### Upcoming reservations

- Collapsible panel for today’s upcoming bookings (for example next few hours, plus late).
- Icon collapse/expand control (accessible name via `aria-label`).
- One-line cue under the title (visible when collapsed too): **none upcoming**, or free-table summary + OK/Tight/Overbooked vs current free capacity (#550).
- Each row: time, guest name, party size, assigned table, soon / due / late hint.
- Select a booking to highlight its table on the plan when assigned.
- Seat a due reservation without leaving Waiter floor (selects the seated table for detail).

### Waiting list on the floor (#551, #558, #561)

- Same Reservations rail: **Add to waitlist** mini form (`data-testid="waiter-floor-add-waitlist"`) for name, party size, phone and/or email, WhatsApp/email notify prefs.
- Compact active queue under upcoming bookings (`data-testid="waiter-floor-waitlist"`): name, party, wait age, channels, status; phone + `tel:` and WhatsApp `https://wa.me/<digits>` when a number is set; **Notify** / **Seat** / **Remove** when `reservation:write`.
- **Seat** opens a compact dialog (`data-testid="waiter-floor-wl-seat-modal"`): guest name, party size, **required table** select (prefers free tables that fit covers). Confirm calls `PUT /waiting-list/{id}/status` with `{ status: "seated", table_id }`, persists `table_id` + `seated_at`, toasts success, refreshes waitlist + floor, and selects that table. Cancel leaves the queue unchanged. Soft-deleted / cancelled entries cannot be seated.
- **Remove** soft-deletes (`deleted_at` + `deleted_by_user_id` via `DELETE /waiting-list/{id}`); active `GET /waiting-list` omits those rows. Success/error use the global compact staff toast (`StaffToastService`, short i18n - never raw API JSON). Soft-fail toast if WhatsApp digits are invalid.
- Reuses staff `POST /waiting-list`, `GET /waiting-list`, `POST /waiting-list/{id}/notify`, status updates (seat requires `table_id`), and soft-delete. Full power-user tab stays on `/reservations`.

### Kitchen / bar / orders strip

- Collapsible section in the **right rail** (under reservations) with compact **waiting / next** cues (v1: ready items, held courses, open checks, payment-pending tables).
- Icon collapse/expand control (same pattern as reservations).
- Cue tap selects the related table (same detail panel as a floor tap). Ready / held / open-check cues also open the in-rail edit-order panel using the cue's `orderId`, even when the canvas table has no `active_order_id` (#548). Courier channels (`satisfecho_delivery` / `marketplace`) are omitted from this strip (use `/courier`).
- **Table + waiting time (#546):** each cue meta line shows **table** (`data-testid="waiter-floor-strip-cue-table"`, or a dash if none) and **waiting age** (`data-testid="waiter-floor-strip-cue-waiting"`), then optional station / open-count. Age metrics by cue kind:
  - **ready** - elapsed since item `status_updated_at` (when marked ready); fallback order `created_at`
  - **held** - elapsed since item `status_updated_at` (hold / last status change); fallback order `created_at`
  - **open_check** - elapsed since order `created_at` (order open duration)
  - **payment** - elapsed since table `activated_at` (table open duration); dash if unknown
- **Keep split (#578):** this strip is **cues only**, not a second KDS. Fullscreen **Kitchen** (`/kitchen`) and **Bar** (`/bar`) stay the prep stations (mark ready, course fire, Call pickup). Staff can open those displays from the strip header (when expanded) and from overflow **⋯** (`data-testid="waiter-floor-overflow-kitchen"` / `waiter-floor-overflow-bar`). Do not add KDS actions on `/waiter`.
- Collapse prefs remembered locally (tenant-scoped); both panels collapsed keep the same rail width (headers only inside; no canvas jump) (#539, #545).

### Service cards (not print cards)

- Status and order cues first.
- No large QR codes on the Waiter floor.
- QR print and PIN tools remain in owner/admin tables setup.

### Entry and home

- Nav entry for waiter and other floor roles.
- Optional default: after login, waiter roles open the Waiter floor (`staff_home_mode=waiter_floor`, or `tables_canvas` for waiter/receptionist). See `docs/0111-staff-home-mode.md` (#523).

## Surfaces

| Surface | Route | Who | Purpose |
|---------|-------|-----|---------|
| **Waiter floor** | `/waiter` | Waiter, receptionist, floor roles (and any staff who can open it) | Run service: live plan, table detail, reservations, waitlist, kitchen/orders cues. Read-only map. |
| **Tables list** | `/tables` | Owner, admin (`table:write`); other floor roles see status-first tiles | QR print cards, PIN, list/tiles. Giant QR stays here, not on Waiter floor. |
| **Tables canvas** | `/tables/canvas` | Owner, admin (`table:write`) | Drag layout, shape palette, décor, floor surcharge, import. The only layout editor. |

The shared staff header (**Orders** / **Waiter Floor** / **Tables**) switches these routes. Overflow **⋯ → Tables setup** on `/waiter` (`data-testid="waiter-floor-setup-link"`, only when `table:write`) is a **jump** to `/tables/canvas`, not an editor on the floor.

### Who edits layout (#580)

Owners and admins edit the floor on **Tables canvas** (`/tables/canvas`) and print QR / PIN from **Tables** (`/tables`). Waiter floor never shows layout drag, add-table, save-layout, shape palette, or QR print chrome. Décor from canvas is visible on `/waiter` but not selectable (`pointer-events: none`; see `docs/0118-floor-decorations.md`). There is no redesign of owner setup in this slice: keep setup on `/tables*`, keep `/waiter` service-only.

### Shared staff POS header (#526)

Orders (`/staff/orders`), Waiter floor (`/waiter`), Tables list (`/tables`), and Tables canvas (`/tables/canvas`) share `app-staff-pos-page-header` (wraps `app-staff-pos-toolbar`). The segment bar lives in a fixed toolbar slot so switching routes does not shift the Orders / Waiter Floor / Tables controls. Smoke: `npm run test:staff-pos-header-alignment --prefix front`.

## Out of scope (first release) - still not shipped

Checked 2026-12-13 against code. These are **not** implemented. Tracking issues:

| Deferred item | What exists today | Tracking |
|---------------|-------------------|----------|
| Replacing kitchen or bar display | **Keep split (product choice):** fullscreen `/kitchen` and `/bar` stay. `/waiter` strip is cues only, with links to those displays. Growing the strip into a KDS is a new issue. | [#578](https://github.com/satisfecho/pos/issues/578) |
| Full host-stand waitlist (SMS paging, multi-day host calendar) | Thin add/list/notify/seat in the Reservations rail (#551, #558, #561). Notify is WhatsApp and/or email. No SMS paging. Waitlist has no date/time (same-day queue). | [#579](https://github.com/satisfecho/pos/issues/579) |
| Redesigning owner tables setup | **Keep split (product choice):** no canvas redesign shipped. Layout, QR, PIN, décor stay on `/tables` and `/tables/canvas`. `/waiter` overflow Tables setup only navigates there. | [#580](https://github.com/satisfecho/pos/issues/580) |

## Issue map

| Issue | Priority | Slice |
|-------|----------|--------|
| [#519](https://github.com/satisfecho/pos/issues/519) | Epic | Tracking |
| [#520](https://github.com/satisfecho/pos/issues/520) | P1 | Waiter floor MVP |
| [#521](https://github.com/satisfecho/pos/issues/521) | P1 | Upcoming reservations |
| [#522](https://github.com/satisfecho/pos/issues/522) | P1 | Service cards / no giant QR |
| [#523](https://github.com/satisfecho/pos/issues/523) | P2 | Waiter default home |
| [#528](https://github.com/satisfecho/pos/issues/528) | P1 | Hub: collapsible panels + table detail on `/waiter` |
| [#530](https://github.com/satisfecho/pos/issues/530) | P2 | Remember pan/zoom (+ last floor) between visits |
| [#531](https://github.com/satisfecho/pos/issues/531) | P2 | Floor themes + day-to-day chrome declutter (overflow) - shipped |
| [#539](https://github.com/satisfecho/pos/issues/539) | P1 | Left canvas + right dual collapsible panels |
| [#545](https://github.com/satisfecho/pos/issues/545) | P1 | Sticky ~60/40 canvas/rail (no jump on collapse) |
| [#546](https://github.com/satisfecho/pos/issues/546) | P2 | Strip cues: waiting time + table - shipped |
| [#547](https://github.com/satisfecho/pos/issues/547) | P2 | Table detail: New order + recent history (configurable N) - shipped |
| [#548](https://github.com/satisfecho/pos/issues/548) | P2 | Edit-order popover + Delivered on floor - shipped |
| [#550](https://github.com/satisfecho/pos/issues/550) | P2 | Icon collapse + reservations empty/overbook one-line cues - shipped |
| [#551](https://github.com/satisfecho/pos/issues/551) | P2 | Add to waitlist + show queue inside Reservations on `/waiter` - shipped |
| [#554](https://github.com/satisfecho/pos/issues/554) | P2 | Picked up button only for takeaway / counter delivery orders - shipped |
| [#555](https://github.com/satisfecho/pos/issues/555) | P2 | Configurable service run checklist + VIP/allergies + Done audit - shipped |
| [#558](https://github.com/satisfecho/pos/issues/558) | P2 | Waitlist: show phone, WhatsApp link, soft-delete Remove - shipped |
| [#559](https://github.com/satisfecho/pos/issues/559) | P2 | Pay dialog for selected table / order on `/waiter` - shipped |
| [#560](https://github.com/satisfecho/pos/issues/560) | P2 | Assign waiter on selected table (instant save + toast) - shipped |
| [#561](https://github.com/satisfecho/pos/issues/561) | P1 | Waitlist Seat dialog must pick table - shipped |
| [#562](https://github.com/satisfecho/pos/issues/562) | P2 | Email invoice: search customers + fullscreen guest form - shipped |
| [#563](https://github.com/satisfecho/pos/issues/563) | P2 | Global compact staff toast (fix waitlist remove feedback) - shipped |
| [#564](https://github.com/satisfecho/pos/issues/564) | P2 | Free now on paid selected table (below New order) - shipped |
| [#580](https://github.com/satisfecho/pos/issues/580) | P2 | Keep layout/QR on `/tables*` (document split; no waiter setup UI) - shipped |

## Global staff toast (#563)

Staff feedback for transient success/error uses one compact corner toast on the staff shell (`app-sidebar` → `app-staff-toast`, `data-testid="staff-toast"`).

- **Service:** `StaffToastService` (`front/src/app/services/staff-toast.service.ts`) - replace-in-place, auto-dismiss ~3.5s, close control, message capped (no raw JSON dumps).
- **Do not** add new per-page `.toast` CSS. Inject `StaffToastService` (or keep a thin `showToast` wrapper) and call `success` / `error` / `show`.
- Waiter floor waitlist **Remove** / **Notify** / **Seat** success and Remove/Notify failures use the global toast (short i18n). Seat form validation stays inline in the seat dialog. Orders migrated to the same host.

## Related enhancements

- Floor layout decorations (walls, plants): [#524](https://github.com/satisfecho/pos/issues/524) - shipped; see `docs/0118-floor-decorations.md`. Waiter floor shows décor behind tables (read-only, not activatable). Edit décor on Tables canvas only (#580).
- Pan/zoom persistence: [#530](https://github.com/satisfecho/pos/issues/530) - shipped on Waiter floor (`WaiterFloorViewPreferenceService`).
- Floor themes + overflow chrome: [#531](https://github.com/satisfecho/pos/issues/531) - shipped (`data-theme` tokens + `waiter-floor.theme.v1` prefs).
- Sticky hub columns: [#545](https://github.com/satisfecho/pos/issues/545) - shipped.
- Waitlist on floor (thin integration of existing waitlist APIs): [#551](https://github.com/satisfecho/pos/issues/551) - shipped.
- Waitlist phone + WhatsApp deep link + soft-delete Remove: [#558](https://github.com/satisfecho/pos/issues/558) - shipped.
- Waitlist Seat must choose table (dialog): [#561](https://github.com/satisfecho/pos/issues/561) - shipped.
- Takeaway / counter **Picked up** on floor (not dine-in Delivered #548): [#554](https://github.com/satisfecho/pos/issues/554) - shipped.
- Service run checklist (tenant/flow/table config, VIP name, allergies, fulfillment log): [#555](https://github.com/satisfecho/pos/issues/555) - **shipped** (Settings → Service run; table detail block; append-only events). See `docs/0119-waiter-service-run.md`.
- Pay dialog from selected table / order (reuse staff settle path): [#559](https://github.com/satisfecho/pos/issues/559) - shipped (`OrderPaymentModalComponent`).
- Assign waiter on selected table (instant API + toast, no Save): [#560](https://github.com/satisfecho/pos/issues/560).
- Email invoice search + fullscreen guest form (extends #549): [#562](https://github.com/satisfecho/pos/issues/562) - shipped on Waiter floor (billing-customer search, order-email chip, tenant-branded guest form → create/link + send). See `docs/0017-billing-customers-factura.md`.
- Global staff toast (same compact look everywhere; fix weird/big waitlist remove feedback): [#563](https://github.com/satisfecho/pos/issues/563) - shipped (`StaffToastService` + shell host; Orders + Waiter floor).
- **Free now** on paid selected table (below New order; reuse `POST /tables/{id}/close`): [#564](https://github.com/satisfecho/pos/issues/564) - shipped.

