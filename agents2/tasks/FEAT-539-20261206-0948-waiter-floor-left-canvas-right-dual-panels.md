# Waiter floor: left canvas + right dual collapsible panels

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/539
- **539**

## Problem / goal
On Waiter floor (`/waiter`), staff need a large floor map on the left and a right rail with two independently collapsible panels (Upcoming reservations + kitchen/orders strip). One panel should be open by default on first visit; later visits restore last expand/collapse. Narrow viewports stack map above panels.

Parent epic: #519. Coordinate with #528 (hub + table detail takeover of the side rail) and #530 (pan/zoom prefs). Design: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Work on **`development`**. Prefer one shell layout around the existing reservations aside + kitchen/orders strip; do not fork a second hub design from #528.
- Wide: left canvas fills remaining space; right rail has two stacked collapsible sections. Both collapsed still leaves a usable map (thin tab/icon strip OK).
- Persist expand/collapse (tenant-scoped browser prefs, same spirit as view prefs); first visit default e.g. reservations open, kitchen collapsed.
- When a table is selected (#528), side rail may switch to table detail and hide/collapse these two until deselected — keep behaviour consistent.
- i18n for section headers; update `docs/0116-waiter-floor-design.md`.
- Smoke: assert layout landmarks / testids for canvas + both panels + collapse persistence if practical (`test:waiter-floor` or extend).
