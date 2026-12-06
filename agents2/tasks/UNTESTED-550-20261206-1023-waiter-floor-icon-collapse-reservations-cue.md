# Waiter floor: icon collapse/expand + reservations one-line empty / free-table overbook cue

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/550
- **550**

## Status
- **WIP → UNTESTED:** Implementation complete on `development` (pending loop committer).
- Icon collapse/expand on reservations + kitchen/orders panels; one-line reservations cue (empty / free tables + OK|Tight|Overbooked).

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

## What was implemented
- `front/src/app/tables/waiter-floor.component.ts`: chevron icon toggles (`aria-label` from existing COLLAPSE/EXPAND keys); `reservationsCue` computed; cue always under title (`data-testid="waiter-floor-reservations-cue"`); empty no longer uses a tall empty block; with upcoming: free table summary + OK/Tight/Overbooked (current free tables/seats vs upcoming parties/guests).
- i18n keys in all `front/public/i18n/*.json` under `WAITER_FLOOR`.
- `docs/0116-waiter-floor-design.md` updated for #550.
- `front/scripts/test-waiter-floor.mjs`: asserts icon toggles + cue presence (including when collapsed).

## Testing instructions
1. App up (e.g. `http://127.0.0.1:14202` on amvara3). Staff login for tenant 1.
2. Open `/waiter`. Confirm reservations + kitchen/orders toggles are **icons** (no “Collapse”/“Expand” text); hover/focus still has accessible names; `aria-expanded` flips on click.
3. With **no** upcoming bookings: under “Upcoming reservations” see a **single** compact “None upcoming” (or locale) line; collapse the panel - cue remains; no tall empty block.
4. With upcoming bookings (seed or create booked reservations in the next 4h): cue shows free table names/count and an **OK / Tight / Overbooked** hint; expand still lists rows.
5. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:waiter-floor --prefix front` (or `node front/scripts/test-waiter-floor.mjs` with DEMO credentials). Expect PASS including “Icon toggles + reservations cue OK (#550)”.
6. Check `docker logs --since 10m pos-front` for no TS/Angular build errors after pull.
