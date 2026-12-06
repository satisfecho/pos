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
