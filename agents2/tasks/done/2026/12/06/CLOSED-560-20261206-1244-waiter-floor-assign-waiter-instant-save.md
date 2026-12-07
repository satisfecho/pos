---
## Closing summary (TOP)

- **What happened:** Waiter floor needed instant table-level waiter assign/clear on `/waiter` (no Save) with toast and live chip updates (#560).
- **What was done:** Compact assign select on table detail (permission-gated), immediate `PUT /tables/{id}/assign-waiter`, toast + local refresh, i18n/docs/handbook, and smoke coverage in `test-waiter-floor.mjs`.
- **What was tested:** Tester PASS on amvara3 (`127.0.0.1:14202`): picker, instant assign/clear toasts, permission gate, smoke OK for #560, docs/handbook gate.
- **Why closed:** All acceptance criteria passed; parent epic remains #519.
- **Closed at (UTC):** 2026-12-06 13:05
---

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

## Test report

- **Date/time (UTC):** 2026-12-06T13:02:49Z start - 2026-12-06T13:04:23Z end
- **Log window:** pos-front / pos-back from ~2026-12-06T12:58Z through 13:04Z (UTC)
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Waiter floor assign-waiter instant save (#560) per Testing instructions (owner UI, clear/unassign, permission gate, smoke, docs/handbook)

### Results
1. Owner/admin opens `/waiter`, selects table, assign select present - **PASS** - Puppeteer: `[data-testid="waiter-floor-assign-waiter-select"]` with 3 options; smoke + focused clear script
2. Instant choose + toast, stay on `/waiter`, no Save - **PASS** - smoke `OK: Assign waiter instant save (#560)` toast `Waiter assignment saved`; focused script `saveButtonsNearAssign: []`
3. Clear to Unassigned + toast - **PASS** - focused script CLEAR `{ok:true,toast:"Waiter assignment saved ×",valueAfter:""}`; back log `PUT /tables/5/assign-waiter` 200
4. Section-default inherited hint when only floor default - **PASS (N/A this run)** - no floor default on selected table (`inheritedHint:false`); code path present (`waiter-floor-assign-waiter-inherited` + floor default fallback in `onWaiterAssign`)
5. Hide picker without `table:write` - **PASS** - template `@if (canManageTableAssignments())` around select; readonly name when not; `UserRole.waiter` in `permissions.py` has `TABLE_READ`/`TABLE_ACTIVATE` but not `TABLE_WRITE` (no waiter password in `.env` for live second login)
6. Automated smoke `test-waiter-floor.mjs` - **PASS** - overall `PASS: Waiter floor hub...` and `OK: Assign waiter instant save (#560)`
7. Docs / handbook gate - **PASS** - `docs/0116-waiter-floor-design.md` lists #560 shipped; handbook en `Assign waiter` / es `Asignar camarero`; PNG not required for compact select

### Overall: **PASS**

### Product owner feedback
Assign waiter on the floor feels immediate and low-friction: pick or clear, get a toast, stay on the map. The control matches tables assign permissions, so waiters without `table:write` will not see an editable picker. Handbook and design doc already describe the behaviour for operators.

### URLs tested
1. http://127.0.0.1:14202/login
2. http://127.0.0.1:14202/dashboard
3. http://127.0.0.1:14202/waiter

### Relevant log excerpts
```
pos-front: Application bundle generation complete. [1.168 seconds] - 2026-12-06T13:02:10.312Z
pos-back: PUT /tables/8/assign-waiter status=200 ... user=ralf@roeber.de  (smoke ~13:01:14Z)
pos-back: PUT /tables/5/assign-waiter status=200 ... user=ralf@roeber.de  (clear ~13:04:14Z)
smoke: OK: Assign waiter instant save (#560): { ok: true, toast: 'Waiter assignment saved ×', ... }
smoke: PASS: Waiter floor hub - ...
focused: PASS focused #560 clear/unassign
```
