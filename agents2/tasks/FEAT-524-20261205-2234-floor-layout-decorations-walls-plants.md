# Floor layout decorations - walls and plants

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/524
- **524**

## Problem / goal
Owners editing a floor layout need non-table décor (**walls**, **plants**) so the plan matches the room and staff can orient on the canvas and Waiter floor. Decorations are visual only: not seats, not orderable, no PIN/QR/orders.

Related: Waiter floor epic #519; existing floor canvas table palette.

## High-level instructions for coder
- Add a second class of **floor decorations** (obstacles/décor) on the layout canvas: at least **wall** (segment or thick rectangle) and **plant** (compact icon/shape).
- Palette on floor layout edit: place, move, resize, rotate if tables already support rotation; delete.
- Persist per floor with the simplest tenant-scoped schema (new model or JSON décor list on floor).
- Show decorations on Waiter floor / read-only service views without edit handles; do not count as vacant seats or join targets.
- i18n for new UI strings; smoke that decorations survive reload and cannot open orders/QR.
- Update docs + CHANGELOG; work on **development**.
- Out of scope: full CAD/import, photo floor backgrounds, bookable/joinable décor.
