# Waiter floor (pantalla de waiter)

**Status:** MVP + service cards + upcoming reservations (`/waiter`, issues [#520](https://github.com/satisfecho/pos/issues/520) / [#521](https://github.com/satisfecho/pos/issues/521) / [#522](https://github.com/satisfecho/pos/issues/522))  
**GitHub:** epic [#519](https://github.com/satisfecho/pos/issues/519); [#520](https://github.com/satisfecho/pos/issues/520), [#521](https://github.com/satisfecho/pos/issues/521), [#522](https://github.com/satisfecho/pos/issues/522), [#523](https://github.com/satisfecho/pos/issues/523)

Staff screen for running the dining room during service. Layout edit and QR print stay in tables setup for owners and admins.

**Shipped:** route `/waiter` (sidebar **Waiter floor**), read-only SVG plan from `GET /tables/with-status`, status colours + covers + open duration + waiter initials + payment chips, tap → `/staff/orders`. Side panel **Upcoming reservations** (`data-testid="waiter-floor-reservations"`): today's booked rows in the next 4 hours plus 60 minutes late grace (tenant timezone); soon/due/late; select highlights assigned table; **Seat** (when `table_id` + `reservation:write`) calls `PUT /reservations/{id}/seat` then opens `/staff/orders`. No QR on Waiter floor. `/tables` tiles hide large QR for roles without `table:write` (status-first service tiles); owners/admins keep QR print on setup tiles. Smoke: `npm run test:waiter-floor`.

## Features

### Floor at a glance

- Read-only floor plan (existing table positions and floors).
- Clear free vs occupied (and payment / awaiting states when available).
- On each table: name, covers, open duration, spend when available, assigned server cue.
- Floor / area switcher; pan and zoom when useful on tablet or handheld.
- Optional filter: my tables vs all tables.

### Open and start orders

- Tap a free table to start or open an order (existing order flows).
- Tap an occupied table to open that table’s active check.
- No layout drag, shape palette, or other setup controls on this screen.

### Upcoming reservations

- Panel for today’s upcoming bookings (for example next few hours, plus late).
- Each row: time, guest name, party size, assigned table, soon / due / late hint.
- Select a booking to highlight its table on the plan when assigned.
- Seat or open a table from a due reservation without leaving the Waiter floor.

### Service cards (not print cards)

- Status and order cues first.
- No large QR codes on the Waiter floor.
- QR print and PIN tools remain in owner/admin tables setup.

### Entry and home

- Nav entry for waiter and other floor roles.
- Optional default: after login, waiter roles open the Waiter floor (`staff_home_mode=waiter_floor`, or `tables_canvas` for waiter/receptionist). See `docs/0111-staff-home-mode.md` (#523).

## Surfaces

| Surface | Who | Purpose |
|---------|-----|---------|
| **Waiter floor** (new) | Waiter, receptionist, floor roles | Run service: plan + reservations + open orders |
| **Tables setup** (existing) | Owner, admin | Layout, QR print, PIN, floor surcharge, import |

### Shared staff POS header (#526)

Orders (`/staff/orders`), Waiter floor (`/waiter`), Tables list (`/tables`), and Tables canvas (`/tables/canvas`) share `app-staff-pos-page-header` (wraps `app-staff-pos-toolbar`). The segment bar lives in a fixed toolbar slot so switching routes does not shift the Orders / Waiter Floor / Tables controls. Smoke: `npm run test:staff-pos-header-alignment --prefix front`.

## Out of scope (first release)

- Replacing kitchen or bar display.
- Full host-stand waitlist product (SMS paging, multi-day host calendar).
- Redesigning owner tables setup beyond keeping it off the waiter path.

## Issue map

| Issue | Priority | Slice |
|-------|----------|--------|
| [#519](https://github.com/satisfecho/pos/issues/519) | Epic | Tracking |
| [#520](https://github.com/satisfecho/pos/issues/520) | P1 | Waiter floor MVP |
| [#521](https://github.com/satisfecho/pos/issues/521) | P1 | Upcoming reservations |
| [#522](https://github.com/satisfecho/pos/issues/522) | P1 | Service cards / no giant QR |
| [#523](https://github.com/satisfecho/pos/issues/523) | P2 | Waiter default home |

## Related enhancements

- Floor layout decorations (walls, plants): [#524](https://github.com/satisfecho/pos/issues/524) - shipped; see `docs/0118-floor-decorations.md`. Waiter floor shows décor behind tables (read-only, not activatable).

