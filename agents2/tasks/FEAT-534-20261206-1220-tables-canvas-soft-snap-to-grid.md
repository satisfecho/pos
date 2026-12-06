# Tables canvas: optional soft snap-to-grid with free placement

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/534
- **534**

## Problem / goal
On `/tables/canvas`, operators want tables to line up neatly without a hard grid that blocks organic layouts. Add **optional soft / magnetic snap**: ease into grid or neighbour align guides within a small threshold while dragging; outside the threshold keep free continuous placement. Hold a modifier (e.g. Alt) to disable snap for a drop. Optional toggle and grid size in canvas chrome. Light visual guides only while dragging. Persist exact saved `x`/`y` (snapped or free).

## High-level instructions for coder
- Work on **`development`**. Extend existing tables canvas drag logic; prefer a small snap helper over a new layout system.
- Soft snap while dragging tables (and décor if cheap): snap when near grid line or neighbour align; free drag otherwise.
- Modifier key (Alt/Option) disables snap for that drag. Canvas chrome: Snap on/off + optional grid size (e.g. 10/20/25 px).
- Visual feedback: faint grid or align guides only while dragging (or when snap on). Setup canvas only for v1 unless sharing with Waiter floor is trivial - never fight Waiter status colours.
- Saved positions remain exact coordinates after drop (snapped or free). Do not force migrate existing layouts.
- Smoke: drag near a grid line snaps; Alt-drag stays free; toggle off restores free drag; reload preserves positions; front build clean in `docker logs --since 10m pos-front`.

## Out of scope
- Hard lock-to-grid only mode as the sole behaviour.
- Changing seat counts, floor CRUD, or Waiter floor service themes (#531).
