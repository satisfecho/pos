# Waiter service run: configurable table checklist + VIP/allergies + Done audit log

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/555
- **555**

## Problem / goal
On `/waiter`, give each open table a simple **service run** checklist (welcome → settle → order → check-back → beverage → dessert → optional close): show only the **next/due** step, one primary **Done** (and **Skip** for optional steps), with **VIP/reservation guest name + allergy cues**, and append-only audit events (timestamp + waiter) for ops.

Design sketch: `docs/0119-waiter-service-run.md`. Floor context: `docs/0116-waiter-floor-design.md`. Related: table detail #547/#528, course pacing #511 / `docs/0112`, loyalty VIP `docs/0066`, epic #519.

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
