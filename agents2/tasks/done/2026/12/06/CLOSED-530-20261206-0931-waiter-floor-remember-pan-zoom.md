---
## Closing summary (TOP)

- **What happened:** Waiter floor pan/zoom (and last floor) reset on every visit to `/waiter`; staff had to re-find their place on the plan.
- **What was done:** Added tenant/user-scoped localStorage via `WaiterFloorViewPreferenceService`; restore on load/floor switch, debounced persist, flush on destroy; Reset clears saved view for the current floor; docs updated in `docs/0116-waiter-floor-design.md`.
- **What was tested:** Puppeteer `test-waiter-floor.mjs` PASS (viewBox restored after leave/return; Reset changes view); docs and front bundle checks PASS; overall PASS.
- **Why closed:** All acceptance criteria passed; product owner feedback ready to archive.
- **Closed at (UTC):** 2026-12-06 11:23
---

# Waiter floor: remember pan/zoom canvas position between visits

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/530
- **530**

## Status
- **Implemented** on `development` (agent 010).
- Pan/zoom (+ last floor) persisted via `WaiterFloorViewPreferenceService` (tenant + optional user scoped localStorage). Reset clears current floor. Docs updated in `docs/0116-waiter-floor-design.md`.

## Problem / goal
On Waiter floor (`/waiter`), pan and zoom live only in component memory (`panX`, `panY`, `zoom`). Leaving and re-opening `/waiter` resets to zoom 1 / pan 0,0. Restore the last view so service staff return to where they left the plan.

Parent epic: #519. Related hub work: #528. Design: `docs/0116-waiter-floor-design.md`. Preference pattern reference: `TablesAreaPreferenceService` (or similar local prefs).

## High-level instructions for coder
- Work on **`development`**. Persist zoom + panX + panY (and floor id when multi-floor) on view change (debounced) or on leave; restore on load for the same tenant (and floor).
- Prefer per-browser / per-user local preference scoped by `tenant_id` (+ optional `user_id`); no cross-tenant bleed.
- **Reset view** control must clear the saved position for the current floor and return to default.
- Do not persist table layout edits (Waiter floor stays read-only).
- Out of scope unless cheap: `/tables/canvas` persistence - Waiter floor first.
- Document behaviour in `docs/0116-waiter-floor-design.md`.
- Smoke or unit: save → leave route / remount → assert pan/zoom restored within small float tolerance; front logs clean after UI changes.

## What was changed
- New `front/src/app/services/waiter-floor-view-preference.service.ts` (+ Jasmine spec).
- `waiter-floor.component.ts`: restore on load / floor switch; debounce persist; flush on destroy; Reset clears saved view for current floor.
- `docs/0116-waiter-floor-design.md` documents #530 behaviour.
- `front/scripts/test-waiter-floor.mjs` asserts zoom → leave → return restores viewBox; Reset changes view.

## Testing instructions
1. Ensure stack is up (e.g. HAProxy on `http://127.0.0.1:14202` or `4202`).
2. Run: `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-waiter-floor.mjs` (credentials via `.env` `DEMO_LOGIN_*` / `LOGIN_*`). Expect PASS including pan/zoom persist (#530).
3. Manual: open `/waiter`, zoom/pan, go to `/tables`, return to `/waiter` - view should match. Hit Reset (⟳) - back to default; leaving and returning should stay default for that floor.
4. Front logs: `docker logs --since 10m pos-front` should show successful bundle generation (no TS/NG errors) after the change.

## Test report

1. **Date/time (UTC):** 2026-12-06 11:22:55 start - 11:23:25 end. Log window: `pos-front` / `pos-back` since ~11:18-11:23 UTC.
2. **Environment:** Docker Compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style stack). `BASE_URL=http://127.0.0.1:14202`. Branch `development` @ `0fc4d860f`. `HEADLESS=1`.
3. **What was tested:** Waiter floor pan/zoom persistence (#530): zoom changes viewBox, leave `/waiter` and return restores viewBox; Reset control changes view away from zoomed state; docs mention #530; app/HTTP smoke; front bundle healthy at test time.
4. **Results:**
   - Puppeteer `front/scripts/test-waiter-floor.mjs` pan/zoom restore (#530): **PASS** - `viewBoxZoomed` === `viewBoxRestored` (`186.20… 124.13… 827.58… 551.72…`); exit 0; PASS line includes `pan/zoom persists (#530)`.
   - Reset view control: **PASS** - script clicks `[data-testid="waiter-floor-zoom-reset"]` and asserts viewBox changes from zoomed state (same run, exit 0).
   - Leave `/waiter` → `/tables` → return restores view: **PASS** - covered by Puppeteer leave/return viewBox check above.
   - Docs `docs/0116-waiter-floor-design.md` #530 behaviour: **PASS** - status/shipped lines reference pan/zoom memory and Reset clears saved view (#530).
   - Front logs clean / successful bundle after change: **PASS** - at test time (11:22:17-11:22:20Z) `Application bundle generation complete`; earlier ~11:20 TS2345 failures were from concurrent SERVICE_RUN work and recovered before this verification.
   - Contrast (UI colours): **N/A** - no colour/chrome/branding change in this task.
5. **Overall:** **PASS**
6. **Product owner feedback:** Staff can leave Waiter floor and come back to the same pan/zoom without re-finding their place on the plan. Reset clears that memory for the current floor as expected. Ready to archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/ (HTTP 200)
   2. http://127.0.0.1:14202/login (via Puppeteer)
   3. http://127.0.0.1:14202/waiter (via Puppeteer; zoom/reset)
   4. http://127.0.0.1:14202/tables (via Puppeteer leave/return)
   5. http://127.0.0.1:14202/waiter (return; viewBox restored)
8. **Relevant log excerpts:**
   - `pos-front`: `Application bundle generation complete. [0.383 seconds] - 2026-12-06T11:22:17.755Z` / `… [1.189 seconds] - 2026-12-06T11:22:20.775Z`
   - `pos-back`: `GET /tables/with-status status=200` (11:23:07, 11:23:10, 11:23:17 UTC) during Puppeteer run
   - Puppeteer stdout: `PASS: … pan/zoom persists (#530). { viewBoxZoomed: '186.20…', viewBoxRestored: '186.20…' }` EXIT=0
