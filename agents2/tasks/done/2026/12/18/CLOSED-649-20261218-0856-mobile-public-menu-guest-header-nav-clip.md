---
## Closing summary (TOP)

- **What happened:** Mobile public-menu guest header clipped Delivery and later nav labels at ~390px via hidden horizontal scroll.
- **What was done:** Guest header CSS wraps on ≤720px (brand+language row 1, full nav row 2) so Delivery/Loyalty/Feedback stay readable; smoke assert and docs note (#649).
- **What was tested:** Tester PASS — mobile labels unclipped, sticky header OK, desktop single-row OK, `test-public-guest-header.mjs` + docs gate.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; Delivery complete.
- **Closed at (UTC):** 2026-12-18 09:04
---

# Mobile public-menu: sticky guest header clips Delivery (and later nav links)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/649
- **649**

## Status
- **TESTING → CLOSED** (020 tester; overall PASS)
- **Delivery:** complete

## Problem / goal
On mobile `/public-menu/1` (~390px), the sticky `app-public-guest-header` packs Menu / Book / Waitlist / Delivery / Loyalty / Feedback (and Careers when enabled) into one row with the language picker. **Delivery is clipped mid-label** and later links sit off-screen. Nav uses `overflow-x: auto` with a hidden scrollbar, so guests get little cue that more destinations exist.

**Expected:** All primary guest nav labels fully readable on mobile without mid-word clipping, or a compact pattern (fewer visible links / overflow menu) so Delivery and peers are reachable without guessing a hidden horizontal scroll.

Fingerprint: `design-review: public-menu/guest-header-nav-clip` (018).

## High-level instructions for coder
- Fix layout/CSS in `front/src/app/shared/public-guest-header.component.ts` (guest header only); do **not** redesign the menu catalog.
- Prefer a mobile-friendly pattern: wrap, smaller chrome, fewer always-visible links, or an overflow/menu control — labels must not clip mid-word; Delivery and later links must be discoverable.
- Repro: open `/public-menu/1` at mobile width, or run design-surface Puppeteer with `DESIGN_SURFACE_PATH=/public-menu/1`, `DESIGN_VIEWPORT=mobile`, `DESIGN_SURFACE_AUTH=none` via `front/scripts/test-design-review-surface.mjs`.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent).
- Keep the change small; no unrelated public-menu catalog or page redesign.

## What was implemented
- Mobile (≤720px): sticky guest header wraps — brand + language on row 1; full nav on a full-width row 2 with `flex-wrap` and no hidden horizontal overflow, so Delivery / Loyalty / Feedback (and Careers) labels stay fully readable.
- Wide viewports keep the single-row nav; scrollbar no longer fully hidden as a last resort.
- Docs: `docs/0028-tenant-public-branding.md` notes the mobile wrap (#649).
- Smoke: `front/scripts/test-public-guest-header.mjs` asserts Delivery / Loyalty / Feedback are fully inside the header + viewport at 390px.

## Testing instructions
1. Open `http://127.0.0.1:14202/public-menu/1` (or local HAProxy port) at **390×844**. Confirm Menu / Book / Waitlist / Delivery / Loyalty / Feedback are fully visible (no “Del…” clip); header may be ~2 rows tall.
2. Scroll the menu — sticky header stays; all nav labels remain readable.
3. At ≥721px width, confirm single-row header still works.
4. Run: `PUPPETEER_EXECUTABLE_PATH=… BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-public-guest-header.mjs` — expect OK including `#649` nav visibility line.
5. Docs gate: `docs/0028-tenant-public-branding.md` mentions guest nav mobile wrap (#649).

**Delivery:** complete

## Test report

1. **Date/time (UTC):** 2026-12-18T09:02:21Z start → 2026-12-18T09:03:45Z end. Log window ~09:02–09:04 UTC.
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; HAProxy `127.0.0.1:14202`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `e272c5bba`; `HEADLESS=1` via `ghcr.io/puppeteer/puppeteer:latest` + bundled Chrome (`PUPPETEER_EXECUTABLE_PATH` under `/home/pptruser/.cache/puppeteer/...`).
3. **What was tested:** Mobile (390×844) `/public-menu/1` guest nav labels fully visible (no mid-word clip); sticky header after scroll; desktop (≥721 / 900px) single-row header; official `test-public-guest-header.mjs` including `#649` assert; docs gate in `docs/0028-tenant-public-branding.md`; contrast on guest header (same component as `/book`).
4. **Results:**
   - Mobile nav labels Menu/Book/Waitlist/Delivery/Loyalty/Feedback fully inside header + viewport at 390px: **PASS** — `tmp/test-649-public-menu-nav.mjs` labels all full words; `headerH≈102`, `flexWrap=wrap`.
   - Sticky header after scroll remains readable: **PASS** — after scroll `top=0`, height≈102, links still unclipped.
   - Desktop single-row header (≥721px): **PASS** — viewport 900×800, `headerH=52`, `flexWrap=nowrap`, all links visible.
   - `node front/scripts/test-public-guest-header.mjs`: **PASS** — `Contrast OK: 5.17:1`; `Nav labels fully visible (#649); header height=73.97px`; final `OK: sticky guest header...`.
   - Docs gate `#649` mobile wrap note: **PASS** — `docs/0028-tenant-public-branding.md` documents guest nav mobile wrap (#649).
   - Contrast (UI): **PASS** — guest header ink vs wash 5.17:1 (≥ AA 4.5:1) on `/book/1` (shared `app-public-guest-header`).
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Mobile guest destinations are readable without hunting a hidden horizontal scroll; the two-row wrap is a clear, small fix. Desktop stays compact on one row. Ready for closer archive.
8. **URLs tested:**
   1. http://127.0.0.1:14202/public-menu/1 (390×844 and 900×800)
   2. http://127.0.0.1:14202/book/1 (official smoke; may canonicalize to slug book path)
   3. http://127.0.0.1:14202/ (health 200)
9. **Relevant log excerpts:**
   ```
   BASE_URL: http://127.0.0.1:14202
   Contrast OK: 5.17:1 (ink=light)
   Nav labels fully visible (#649); header height=73.96875px
   OK: sticky guest header on /book (contrast AA), hero Book CTA scrolls to form, menu link resolves.
   Mobile nav: Delivery/Loyalty/Feedback full labels; flexWrap=wrap; headerH≈102
   Desktop nav: flexWrap=nowrap; headerH=52
   pos-front: Application bundle generation complete (no TS/NG build errors in window)
   ```
