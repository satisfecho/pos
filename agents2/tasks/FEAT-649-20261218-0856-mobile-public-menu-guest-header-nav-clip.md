# Mobile public-menu: sticky guest header clips Delivery (and later nav links)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/649
- **649**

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
