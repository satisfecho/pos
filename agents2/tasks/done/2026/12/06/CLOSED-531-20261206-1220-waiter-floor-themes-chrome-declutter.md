---
## Closing summary (TOP)

- **What happened:** Waiter floor looked like a flat dark square with too much day-to-day chrome, so staff needed selectable room themes and a decluttered toolbar.
- **What was done:** Shipped Night/Day/Grid/Soft themes (`data-theme` + localStorage prefs), moved theme/legend/zoom/Tables setup under overflow **⋯**, and updated docs/handbook/i18n/smoke.
- **What was tested:** Manual + `test:waiter-floor` PASS for default Night, overflow chrome, theme/zoom restore, sticky layout, docs gate, and clean front logs.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 17:35
---

# Waiter floor: beautiful floor themes + day-to-day chrome declutter

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/531
- **531**

## Status
Implemented on `development` (agent 010). Theme prefs + overflow chrome shipped; awaiting tester.

## Problem / goal
Waiter floor (`/waiter`) reads as a flat dark square with weak room atmosphere and too much chrome for day-to-day service. Staff need a visually excellent floor map with selectable themes, status colours that stay dominant, and non-daily controls tucked behind a compact overflow so the map stays clear under pressure. Parent epic #519. Complements #528 (hub panels), #526 (shared header), #530 (pan/zoom). See `docs/0116-waiter-floor-design.md` if present.

## High-level instructions for coder
- Work on **`development`**. Prefer CSS theme tokens + light chrome refactor over rewriting floor data or order flows.
- Add selectable floor **themes** (tenant default and/or per-waiter preference) that give the canvas dining-room atmosphere without fighting free / occupied / reserved / payment status colours.
- Declutter day-to-day chrome: keep primary service actions visible; move setup / rare controls under a compact overflow (ellipsis) menu.
- Keep touch targets large and motion calm; do not break sticky canvas/rail layout (#545) or dual panels (#539).
- Persist theme choice with existing prefs patterns (local and/or tenant setting with sensible default).
- Smoke: `/waiter` loads themed floor; status colours still readable; overflow hides non-daily controls; `docker logs --since 10m pos-front` clean after change.

## Out of scope
- Redesigning kitchen strip order logic or reservation seating APIs.
- Hard redesign of Tables setup canvas (unless a shared util is trivial and already shared).

## What changed
- Floor themes **Night** (default), **Day**, **Grid**, **Soft room** via CSS tokens on `data-theme` (`waiter-floor-canvas`).
- Preference persisted in `localStorage` as `waiter-floor.theme.v1.t{tenant}.u{user|anon}` (`WaiterFloorViewPreferenceService`).
- Day-to-day chrome: floor tabs + Refresh stay visible; theme picker, status legend, zoom +/-/reset, and Tables setup live under overflow **⋯** (`waiter-floor-overflow`).
- Docs: `docs/0116-waiter-floor-design.md`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.
- i18n keys under `WAITER_FLOOR.THEME_*` / `OVERFLOW_*` / `LEGEND_SECTION` / `ZOOM_SECTION` in all locales.
- Smoke script `front/scripts/test-waiter-floor.mjs` covers theme switch + restore and zoom via overflow.

## Testing instructions
1. Open `/waiter` (demo tenant). Confirm canvas default theme is **Night** (`data-theme="night"` on `waiter-floor-canvas`) with soft vignette (not a flat grey slab). Status table colours still readable.
2. Tap **⋯** (`waiter-floor-overflow`). Confirm menu shows theme picker, legend, zoom controls, and (if `table:write`) Tables setup. Confirm legend is **not** in the main toolbar strip.
3. Select **Day**, then leave `/waiter` and return: theme stays **Day**. Repeat for **Grid** (faint grid behind tables) and **Soft room**. Changing theme must not reset pan/zoom or table selection.
4. With overflow open, zoom in several times, leave and return: viewBox restores (#530 still works via overflow). Reset view restores default zoom.
5. Confirm sticky ~60/40 canvas/rail and dual panels still work (#545/#539); `docker logs --since 10m pos-front` has no Angular/TS errors after load.
6. Automated: `BASE_URL=http://127.0.0.1:14202` (or local HAProxy port) `npm run test:waiter-floor --prefix front` (needs demo login env). Coder already passed this smoke including theme restore.
7. Docs gate: `docs/0116-waiter-floor-design.md` mentions #531 themes + overflow; handbook EN/ES Waiter floor section mentions **⋯** themes.

### Updated paths
- `front/src/app/tables/waiter-floor.component.ts`
- `front/src/app/services/waiter-floor-view-preference.service.ts`
- `front/src/app/services/waiter-floor-view-preference.service.spec.ts`
- `front/scripts/test-waiter-floor.mjs`
- `front/public/i18n/*.json` (theme/overflow keys)
- `docs/0116-waiter-floor-design.md`
- `front/public/manual-usuario/content/en.html`
- `front/public/manual-usuario/content/es.html`

## Test report

1. **Date/time (UTC):** 2026-12-06 17:33:29 start; finished ~17:35:00. Log window: `docker logs --since 15m` on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced). Headless Chromium via `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`.
3. **What was tested:** Waiter floor themes (Night/Day/Grid/Soft), overflow chrome declutter, theme + pan/zoom persistence, sticky ~60/40 layout, docs/handbook gate, contrast of theme empty-text tokens, automated `test-waiter-floor.mjs`.
4. **Results:**
   - Default **Night** + vignette (not flat grey): **PASS** - `data-theme="night"`; `backgroundImage` radial vignette + linear gradient.
   - Overflow **⋯** has themes, legend, zoom, Tables setup; legend not in main strip: **PASS** - all four `waiter-floor-theme-*`, zoom in/out/reset, tables setup present; `legendInMainToolbarGuess=false`.
   - Theme persist Day / Grid / Soft; theme change does not wipe zoom: **PASS** - after leave `/waiter`→`/orders`→`/waiter`, theme stayed `day`; Grid showed faint `1px` grid layers; official smoke `themeRestored: 'day'` with viewBox restored after zoom.
   - Zoom via overflow + reset (#530): **PASS** - smoke reported `viewBoxZoomed` then `viewBoxRestored` matching; zoom controls under overflow.
   - Sticky ~60/40 + dual panels; clean front logs: **PASS** - layout grid `578px / 386px` (~60/40); smoke sticky widths OK; `pos-front` logs in window had no Angular/TS compile errors.
   - Automated `test:waiter-floor`: **PASS** - exit 0; PASS line includes themes/overflow (#531).
   - Docs gate: **PASS** - `docs/0116-waiter-floor-design.md` cites #531 themes + overflow; handbook EN/ES Waiter floor list item documents **⋯** themes.
   - Contrast (theme empty-text tokens vs `--wf-floor-base`): **PASS** - Night title 15.57 / muted 6.41; Day title 13.58 / muted 3.62 (secondary); Grid title 14.71; Soft title 12.47. Status fills remain distinct colour chips on the floor (not used as body text on the wash).
5. **Overall:** **PASS**
6. **Product owner feedback:** Floor atmosphere is clearly better than a flat dark slab, and tucking theme/legend/zoom behind **⋯** keeps the map usable during service. Theme memory and zoom memory both behaved correctly on return to `/waiter`. Docs and handbook already match what staff will see.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login
   2. http://127.0.0.1:14202/waiter
   3. http://127.0.0.1:14202/orders
   4. http://127.0.0.1:14202/waiter (return for theme restore)
8. **Relevant log excerpts:**
   - Official smoke: `PASS: Waiter floor hub - ... themes/overflow (#531), pan/zoom persists (#530). { themeRestored: 'day', viewBoxZoomed: '...', viewBoxRestored: '...' }`
   - Focused check: `INITIAL.theme=night`, `MENU.themes=[true,true,true,true]`, `AFTER_NAV_THEME=day`, Grid `bgImage` includes `1px` grid lines.
   - `pos-front`: no TS/NG error lines in the 15m window after the runs; `pos-back` access logs only (e.g. `/waiting-list` 200).
