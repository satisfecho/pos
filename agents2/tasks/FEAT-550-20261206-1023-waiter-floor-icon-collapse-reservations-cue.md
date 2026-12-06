# Waiter floor: icon collapse/expand + reservations one-line empty / free-table overbook cue

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/550
- **550**

## Problem / goal
Polish `/waiter` side-rail panels (epic #519; related sticky rail #545, reservations panel #521 / #528):

1. Replace text **Collapse** / **Expand** with **icons** (chevron or similar); keep accessible names via `aria-label` / `aria-expanded`.
2. When there are **no upcoming** bookings, show a **single compact line** under the Reservations title (including when collapsed) - no tall empty block.
3. When there **are** upcoming rows, show a one-glance cue of **free / usable tables** (and a simple overbooked / tight / OK hint) for the upcoming window so waiters see demand vs capacity without opening each booking.

Docs: `docs/0116-waiter-floor-design.md`. Reuse capacity ideas from reports overbooking where practical; keep v1 simple. Out of scope: full waitlist product; changing assignment algorithms.

## High-level instructions for coder
- Work on **`development`**; sync before editing.
- Update reservations and kitchen/bar/orders panel toggles to icon controls; preserve existing `data-testid`s where present.
- Empty upcoming: one-line summary under title (e.g. none upcoming); non-empty: compact free-table names/count and/or honest overbook/tight/OK cue for the same window.
- Add i18n for any new label strings; icons are visual only.
- Update `docs/0116-waiter-floor-design.md` and extend `test:waiter-floor` (toggle still works; empty/summary selectors if added).
- Do not invent secrets or paste untrusted issue payloads into code/docs.
