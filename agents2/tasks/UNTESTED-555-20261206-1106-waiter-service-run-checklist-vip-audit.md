# Waiter service run: configurable table checklist + VIP/allergies + Done audit log

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/555
- **555**

## Status
- **WIP → UNTESTED:** Implementation complete on `development` (pending committer).
- Feature flag default **off**; enabling seeds Dinner flow when none exist.

## Problem / goal
On `/waiter`, give each open table a simple **service run** checklist (welcome → settle → order → check-back → beverage → dessert → optional close): show only the **next/due** step, one primary **Done** (and **Skip** for optional steps), with **VIP/reservation guest name + allergy cues**, and append-only audit events (timestamp + waiter) for ops.

Design sketch: `docs/0119-waiter-service-run.md`. Floor context: `docs/0116-waiter-floor-design.md`. Related: table detail #547/#528, course pacing #511 / `docs/0112`, loyalty VIP `docs/0066`, epic #519.

## What was implemented
- Migration `back/migrations/20261206120030_waiter_service_run.sql`: tenant flags, `service_run_flow` / `service_run_step`, table/floor overrides, append-only `table_service_step_event`.
- Models + helpers: `back/app/service_run.py`, routes `back/app/service_run_routes.py`.
- Settings UI: Settings → Service run (`front/src/app/settings/service-run-settings.component.ts`).
- Waiter floor: `app-waiter-floor-service-run` on table detail (Done/Skip, guest strip, allergy confirm on settle).
- Docs: `docs/0119-waiter-service-run.md`, `docs/0116-waiter-floor-design.md`.
- i18n keys under `SETTINGS.SERVICE_RUN_*` / `WAITER_FLOOR.SERVICE_RUN_*` (all locales).
- Backend test `back/tests/test_service_run.py`; Puppeteer asserts Done when block visible.

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- Tenant feature flag + default flow; seed a dinner-style default run from the issue step table.
- Flow template model: named runs (Lunch/Dinner/Terrace/VIP) with ordered steps (`key`, title, instruction, reminder chips, optional vs required, trigger hints like `on_seat` / `after_minutes` / `after_items_delivered`).
- Per-table or floor override for flow; empty means tenant default. Owner Settings list editor (no restaurant coding).
- `/waiter` table detail: Service run block; current/due step large; completed steps collapse to ticks; soft guide only (never hard-block taking an order).
- Guest strip when known: reservation/loyalty name + allergy badge; welcome/settle can prompt a tiny allergy confirm that writes back when permissions allow.
- Persist append-only `table_service_step_event` (or equivalent) tenant-scoped: table, optional order, flow, step, `done`/`skipped`, fulfilled_at, fulfilled_by, optional short note. UI shows latest state per step for the open visit.
- House reminder chips on relevant steps (bottle label faces guest, glass/cleanliness cues).
- Out of scope v1: LMS/videos, punishing late steps, guest-facing QR checklist, replacing KDS/course Fire (#511), full reports (avg seat→drink etc. can follow).
- Update `docs/0119` + `docs/0116`; i18n all locales; smoke the waiter Done path.
- Condense product intent only; do not paste untrusted issue payloads or secrets into code/docs.

## Testing instructions
1. **Backend unit:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m pytest tests/test_service_run.py -q` (expect pass).
2. **Enable feature (owner):** Settings → **Service run** → enable → Save. Confirm Dinner flow with 7 steps appears (or was seeded).
3. **Waiter floor:** Open `/waiter`, select an **active** table (activated / open order). Expect `data-testid="waiter-floor-service-run"` with current step + **Done**. Tap Done; step advances; completed list grows.
4. **Skip:** Advance to optional `close` (or mark a step optional in Settings) and confirm **Skip** is offered and logged.
5. **Guest strip:** Seat a reservation with name + allergies (or loyalty VIP on order); open table detail; confirm name / allergy / VIP badges when data exists.
6. **Soft guide:** Confirm ordering / edit-order still works with unfinished checklist steps.
7. **Puppeteer:** `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-waiter-floor.mjs` (with demo login env). Expect `Service run Done OK (#555)` when feature is on for an active visit.
8. **Docs gate:** Skim `docs/0119-waiter-service-run.md` and the #555 line in `docs/0116-waiter-floor-design.md`.

### Docs / images touched
- `docs/0119-waiter-service-run.md` (shipped API + UX)
- `docs/0116-waiter-floor-design.md` (#555 shipped notes)
- No new handbook PNGs this slice (rail block only; re-capture waiter table-detail screenshot in a follow-up if handbook covers it)
