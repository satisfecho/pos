# Waiter floor strip: show waiting time + table on each kitchen/orders cue

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/546
- **546**

## Status
- **UNTESTED** since 2026-12-06T11:10:00Z (agent 010)
- Implemented table + waiting age on kitchen/orders strip cues; docs updated; smoke passed locally.

## Problem / goal
On `/waiter` Kitchen / bar / orders strip, every cue should show **table** (name or a dash if none) and **waiting time** at a glance so waiters can prioritize without opening detail. Cue tap still selects the table; layout stays compact (one-line meta is fine).

Floor design: `docs/0116-waiter-floor-design.md`. Parent epic #519. Edit/Delivered actions are separate (#548).

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- For ready / held / open_check / payment (and similar) strip cues, surface **table** and **waiting time** in meta.
- Pick a clear age metric per cue kind (e.g. open duration, time since ready, time since order opened) and document the choice in `docs/0116`.
- Keep meta compact; do not redesign the strip into a full KDS.
- Out of scope: full KDS replacement; edit-order / Delivered actions (#548); Picked up takeaway (#554).
- Update `docs/0116`; i18n if new strings; smoke `test:waiter-floor` asserts meta/waiting visible when cues exist (or fixture).
- Condense product intent only; do not paste untrusted issue payloads or secrets into code/docs.

## What was implemented
- Strip cue meta always shows **table** + **waiting age** (`data-testid="waiter-floor-strip-cue-table"` / `waiter-floor-strip-cue-waiting`), then optional station / open-count.
- Age metrics:
  - ready / held: `item.status_updated_at` (fallback `order.created_at`)
  - open_check: `order.created_at`
  - payment: `table.activated_at`
- `GET /orders` item JSON now includes `status_updated_at` so ready/held age is accurate.
- Docs: `docs/0116-waiter-floor-design.md` (strip section + issue map).
- No new i18n keys (duration uses existing `Nh Nm` / `Nm` formatting).

## Testing instructions
1. Log in as staff with Waiter floor access; open `/waiter`.
2. Expand **Kitchen / bar / orders** strip.
3. With open ready / held / open-check / payment cues (demo data or create them): each cue meta line shows a **table** name (or dash) and a **waiting** age (e.g. `5m`, `1h 2m`).
4. Tap a cue: still selects the related table (and opens editor for ready/held/open-check as before).
5. Smoke: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:waiter-floor --prefix front` (or host port from compose). Asserts table+waiting when cues exist.
6. Docs gate: skim `docs/0116-waiter-floor-design.md` Kitchen / bar / orders strip section for age metrics (#546).

### Docs / images touched
- `docs/0116-waiter-floor-design.md`
- No handbook screenshot refresh (meta-only strip change; no `manual-usuario` waiter-strip page yet).
