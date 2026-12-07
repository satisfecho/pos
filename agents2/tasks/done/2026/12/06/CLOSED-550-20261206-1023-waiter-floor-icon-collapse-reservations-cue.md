---
## Closing summary (TOP)

- **What happened:** Waiter floor side-rail polish for icon collapse/expand and a one-line reservations capacity cue (#550).
- **What was done:** Chevron icon toggles with aria labels on reservations and kitchen/orders panels; always-visible one-line cue (empty or free tables + OK/Tight/Overbooked); i18n, docs, and `test:waiter-floor` updates.
- **What was tested:** Puppeteer `test:waiter-floor` and focused cue checks on amvara3 (`127.0.0.1:14202`) - icon toggles, aria-expanded, empty and summary cues (including collapsed), front build; overall **PASS**.
- **Why closed:** All acceptance criteria passed; tester handed off CLOSED.
- **Closed at (UTC):** 2026-12-06 15:25
---

# Waiter floor: icon collapse/expand + reservations one-line empty / free-table overbook cue

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/550
- **550**

## Status
- **TESTING → CLOSED:** Tester verification **PASS** (2026-12-06 UTC).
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

## Test report

1. **Date/time (UTC):** start 2026-12-06T15:22:33Z, end 2026-12-06T15:24:58Z. Log window: pos-front/pos-back ~15:07-15:25Z (bundle recovery after earlier unrelated TS2339).
2. **Environment:** docker compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `564c7d995`; HEADLESS=1 Puppeteer via `node front/scripts/test-waiter-floor.mjs` (+ focused `tmp/check-550-cue.mjs`).
3. **What was tested:** Icon collapse/expand on reservations + kitchen/orders; empty + summary reservations cue (free tables + OK/Tight/Overbooked); cue while collapsed; aria-label / aria-expanded; smoke `test:waiter-floor`; front build logs; light contrast on cue/icon chrome.
4. **Results:**
   - Icon toggles (SVG + aria-label, no Collapse/Expand button text): **PASS** - evaluate showed `resSvg`/`stripSvg` + aria-labels; focused check `hasCollapseText: false`, label "Collapse".
   - `aria-expanded` flips on click: **PASS** - true → false after toggle click.
   - Empty upcoming one-line cue + remains when collapsed: **PASS** - first smoke `cueState: empty`; collapsed cue selector asserted in script.
   - Upcoming free-table + OK/Tight/Overbooked cue: **PASS** - created booked reservation id 77 (~+90m); retest `cueState: summary`; focused UI `2 free: T05, T07 · Tight` with `data-cue-level=tight`; cue still present when collapsed.
   - Smoke `test:waiter-floor` (#550 line): **PASS** - twice (empty then summary); overall script PASS.
   - Front build (no current TS/Angular fail): **PASS** - last `Application bundle generation complete` at 2026-12-06T15:15:02.820Z; earlier `orderBelongsToTable` failures cleared before verification.
   - Contrast (cue muted + level colors / icon btn): **PASS** - icon uses `--color-text`; cue muted `#6b7280`-family; Tight level `#d97706` on light rail (readable chrome).
5. **Overall:** **PASS**
6. **Product owner feedback:** Waiters get chevron toggles without losing a11y names, and the reservations rail always shows a one-line capacity cue even when collapsed. Tight/OK/Overbooked against free tables is glanceable enough for floor triage without opening each booking.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/waiter
8. **Relevant log excerpts:**
```
Icon toggles + reservations cue OK (#550): empty
Icon toggles + reservations cue OK (#550): summary
PASS: Waiter floor hub - collapse toggles, table select stays on /waiter, ...
Application bundle generation complete. [1.197 seconds] - 2026-12-06T15:15:02.820Z
```
