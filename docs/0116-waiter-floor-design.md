# Waiter floor (pantalla de waiter) — design note

**Date:** 2026-12-05  
**Status:** Proposed  
**GitHub:** epic #519; #520, #521, #522, #523  

## Product question

Should Satisfecho give waiters a dedicated service screen, or only clean up the existing tables management UI?

**Recommendation:** Add a dedicated **Waiter floor** (service mode). Keep existing tables setup (layout edit, QR print, floor config) for owners/admins. Do not force waiters to work inside a setup screen.

## Competitor patterns (neutral summary)

Sources reviewed 2026-12-05: Toast Table Service, Lightspeed K-Series Floor Plan, Square floor plan, Upserve/Lightspeed floor plan, Revel table layout + reservations, Paloma host stand, Toast Tables reservations.

| Pattern | What competitors do |
|---------|---------------------|
| Service vs setup | Floor **service** screen is the waiter home during service. Layout / shape editing is a separate manager or back-office task. |
| Table at a glance | Free vs occupied (colour). On occupied: table name, covers, open-check timer, spend, server badge/initials. |
| Primary action | Tap free table → start / open order. Tap occupied → open that check. No QR codes on the service tile. |
| Own vs others | Optional filter: my tables vs all; badges show who owns the check. |
| Zoom / zones | Multi-area switcher; pan/zoom so handhelds stay usable. |
| Side list | Optional list of open checks / active tables for fast scan. |
| Reservations | Host/waiter strip or tab: today upcoming (soon / late / later), seat onto a free table; sometimes next booking shown on the table. |

## Target waiter jobs

1. See the room: which tables are free, sat, waiting to pay.  
2. See **upcoming reservations** for the shift (time, name, party size, table).  
3. Open or start the right order in one tap.  
4. Avoid layout editing, giant QR print chrome, and manager-only controls during service.

## Proposed product shape

| Surface | Audience | Role |
|---------|----------|------|
| **Waiter floor** (new) | Waiter (and receptionist / floor roles) | Read-only floor plan + status + upcoming reservations + tap → order |
| Tables setup (existing) | Owner / admin | Layout edit, QR print, PIN, floor surcharge, CSV, etc. |

Optional later: compact “print QR” view stays in setup only.

## MVP acceptance themes

- Read-only canvas (or equivalent spatial view) with live status.  
- Upcoming reservations panel for today (next N hours).  
- Tap table → existing order flow.  
- No layout drag/edit; no large QR on service cards.  
- Clear entry from nav / role home for waiters.

## Out of scope for MVP

- Replacing kitchen/bar KDS.  
- Full host-stand waitlist product (can follow).  
- Redesigning owner tables setup beyond hiding it from the waiter path.

## Issue map

| Issue | Priority | Slice |
|-------|----------|--------|
| [#519](https://github.com/satisfecho/pos/issues/519) | Epic | Tracking |
| [#520](https://github.com/satisfecho/pos/issues/520) | P1 | Waiter floor MVP |
| [#521](https://github.com/satisfecho/pos/issues/521) | P1 | Upcoming reservations |
| [#522](https://github.com/satisfecho/pos/issues/522) | P1 | Service cards / no giant QR |
| [#523](https://github.com/satisfecho/pos/issues/523) | P2 | Waiter default home |
