# Waiter floor: remember pan/zoom canvas position between visits

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/530
- **530**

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
