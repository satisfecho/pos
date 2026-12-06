# Waiter floor: assign waiter on selected table (instant save + toast)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/560
- **560**

## Problem / goal
On `/waiter`, when a table is selected and has no table-level waiter, show a compact waiter picker. On choose or clear, persist immediately via existing `PUT /tables/{id}/assign-waiter` (no Save button), toast success/error, and refresh floor chip / detail so initials and name update. Parent epic #519; related table detail #547. Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Reuse `ApiService.assignWaiterToTable` and the tables-canvas assign patterns; do not invent a second assign API.
- Table detail: if `assigned_waiter_id` is empty, show Select waiter (native select or short staff/waiter list). Optional hint for inherited section default (`effective_waiter_*`).
- On change: call assign immediately; disable control briefly while in flight; toast; update selected table + canvas cue without full reload.
- Hide picker when the user lacks assign-waiter permission (same rules as tables assign).
- Nice-to-have if cheap: change/unassign when already assigned, still instant-save.
- Out of scope: drag-assign on SVG map; auto-assign logged-in user without a tap; redesign floor default waiter settings.
- i18n; update `0116` briefly; smoke the assign path (waiter floor or API + UI assert).
- Work on `development`.
