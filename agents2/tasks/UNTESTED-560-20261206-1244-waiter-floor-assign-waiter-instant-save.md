# Waiter floor: assign waiter on selected table (instant save + toast)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/560
- **560**

## Status
- **Implemented** on `development` (agent 010). Ready for tester.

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

## Implementation summary
- Waiter floor table detail (`waiter-floor.component.ts`): when `table:write`, show compact select (`data-testid="waiter-floor-assign-waiter"` / `-select`); change/clear calls `ApiService.assignWaiterToTable` immediately; disable while in flight; toast success/error; patch selected table + canvas `assigned_*` / `effective_*` (floor default when cleared) without full reload.
- Without permission: readonly waiter name in facts (picker hidden).
- Nice-to-have included: change/unassign when already assigned.
- i18n: `WAITER_FLOOR.ASSIGN_WAITER_OK` / `ASSIGN_WAITER_FAIL` in all locales; reuses `TABLES.ASSIGNED_WAITER` / `UNASSIGNED` / `SECTION_DEFAULT`.
- Docs: `docs/0116-waiter-floor-design.md`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.
- Smoke: `front/scripts/test-waiter-floor.mjs` asserts picker + instant assign toast.

## Testing instructions
1. Log in as owner/admin (tenant 1) with `table:write`. Open `/waiter`, tap a table.
2. Confirm table detail shows **Assigned Waiter** select (`data-testid="waiter-floor-assign-waiter-select"`). If the table has no table-level waiter but a floor default, confirm the section-default hint.
3. Choose a waiter: no Save button; toast success; floor initials chip / colour updates without leaving `/waiter`. Clear to Unassigned: toast + chip falls back to floor default (or empty).
4. Log in as a role without `table:write` (e.g. waiter if that role lacks it): picker must be hidden; assigned/effective name may show as readonly.
5. Automated: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (credentials via `.env` `DEMO_LOGIN_*`). Expect OK line for assign waiter (#560) and overall PASS.
6. Docs gate: `docs/0116-waiter-floor-design.md` mentions #560 shipped; handbook en/es Waiter floor list includes Assign waiter / Asignar camarero.

**Docs / handbook paths updated:**
- `docs/0116-waiter-floor-design.md`
- `front/public/manual-usuario/content/en.html`
- `front/public/manual-usuario/content/es.html`
- (screenshot `front/public/manual-usuario/img/waiter-floor.png` not re-captured; UI change is a compact select in existing detail panel)
