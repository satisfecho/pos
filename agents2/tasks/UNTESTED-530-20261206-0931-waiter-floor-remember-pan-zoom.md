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
