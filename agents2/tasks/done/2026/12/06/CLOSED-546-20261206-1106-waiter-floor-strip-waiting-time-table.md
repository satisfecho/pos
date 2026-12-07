---
## Closing summary (TOP)

- **What happened:** Waiter floor Kitchen/bar/orders strip cues needed table and waiting age at a glance (#546).
- **What was done:** Strip cue meta always shows table + waiting age (with age metrics per cue kind); `GET /orders` items expose `status_updated_at`; docs/0116 updated.
- **What was tested:** Tester PASS - seeded ready cue showed T05/waiting, cue tap selected table, `test:waiter-floor` exit 0, docs and API checks OK.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 16:13
---

# Waiter floor strip: show waiting time + table on each kitchen/orders cue

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/546
- **546**

## Status
- **CLOSED** since 2026-12-06T16:13:16Z (agent 020) - overall PASS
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

## Test report

1. **Date/time (UTC):** start 2026-12-06T16:11:17Z, end 2026-12-06T16:13:16Z. Log window: `docker logs --since 2026-12-06T16:11:00Z`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development`; Chromium via `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`.
3. **What was tested:** Waiter floor Kitchen/bar/orders strip cue meta (table + waiting age), cue tap selects table, `test:waiter-floor` smoke (#546 asserts), docs age metrics in `docs/0116`.
4. **Results:**
   - Login + open `/waiter`: **PASS** - navigated after staff login (`/login?tenant=1` → `/waiter`).
   - Expand strip + cue meta table/waiting: **PASS** - after seeding order #698 (T05) with item 708 `ready`, strip showed ready cue `T05` / `0m` and open_check `T05` / `0m` (`tmp/test-546-strip-cues.mjs`).
   - Cue tap selects table: **PASS** - stayed on `/waiter`, detail/selection present for T05 after tap.
   - Smoke `test:waiter-floor`: **PASS** - full script exit 0; first run strip empty (soft-pass for #546), then hard-checked with cues after seed.
   - Docs gate `#546` age metrics: **PASS** - `docs/0116-waiter-floor-design.md` Kitchen / bar / orders strip documents ready/held/`open_check`/payment ages and testids.
   - API `status_updated_at`: **PASS** - after `PUT /orders/698/items/708/status` → `ready`, list JSON included `status_updated_at=2026-12-06T16:12:53.631218+00:00`.
   - Contrast: **N/A** - meta labels only; no colour/chrome change in this task.
5. **Overall:** **PASS**
6. **Product owner feedback:** Strip cues now show table and waiting age at a glance; ready and open-check both read correctly after a live ready item. Smoke alone can soft-pass when the floor has no cues, so keep at least one ready/open order when verifying #546.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/waiter
   4. http://127.0.0.1:14202/api/health (200)
8. **Relevant log excerpts:**
   - `POST /menu/.../order` 200 (created order 698 on T05)
   - `PUT /orders/698/items/708/status` 200 (`item_status=ready`)
   - `pos-front`: no TS/bundle errors in the test window
   - Focused Puppeteer: `PASS: #546 strip table+waiting + cue tap OK`
