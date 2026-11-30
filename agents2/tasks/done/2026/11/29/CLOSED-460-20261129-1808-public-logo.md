---
## Closing summary (TOP)

- **What happened:** Public marketing navs used a generic gradient mark instead of the Satisfecho four-square logo.
- **What was done:** Shared `satisfecho-brand-mark` component (favicon.svg) replaced wrong marks on landing, pricing, features, feature-detail, about, and user-manual; obsolete gradient styles removed; CHANGELOG updated.
- **What was tested:** Brand mark script PASS on 6 pages; landing/pricing/features/about smokes PASS; front rebuild clean; overall tester PASS.
- **Why closed:** All criteria passed.
- **Closed at (UTC):** 2026-11-30 15:40
---

# Public Satisfecho logo on marketing pages (#460)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/460
- **460**

## Status
- **CLOSED** - verification PASS (tester)

## Problem / goal
Public marketing pages (e.g. pricing nav) show a generic mark (`pricing-nav__mark`) instead of the real Satisfecho logo (four squares, like tables). Update public pages to use the correct Satisfecho logo asset.

## High-level instructions for coder
- Find where `pricing-nav__mark` (and similar public nav marks) are defined in `front/`.
- Locate the existing Satisfecho logo asset already used elsewhere in the app or brand kit; reuse it - do not invent a new brand.
- Replace the incorrect mark on public pages (pricing and any sibling public nav that uses the same wrong mark) with the real logo.
- Keep layout accessible (alt text / aria). Preserve responsive sizing.
- Work on **`development`**. Smoke: public `/pricing` (and landing if affected) show the correct logo; front build clean in `docker logs --since 10m pos-front`.
- Update CHANGELOG if user-visible.

## What was done
- Added shared `front/src/app/shared/satisfecho-brand-mark.component.ts` that renders `/favicon.svg` (existing four hollow squares / tables mark), decorative (`alt=""`, `aria-hidden`), `data-testid="satisfecho-brand-mark"`.
- Replaced gradient CSS marks on: landing, pricing, features, feature-detail, about, user-manual nav brands.
- Removed obsolete `*-nav__mark` gradient styles.
- CHANGELOG `[Unreleased]` Fixed entry for #460.
- Front rebuild succeeded (no TS/NG errors in `pos-front` logs). Served lazy chunks for those pages contain `satisfecho-brand-mark` and no old purple-orange gradient fill.

## Testing instructions

1. App up (local HAProxy e.g. `http://127.0.0.1:4202` or amvara3 `http://127.0.0.1:14202` / `https://pos-dev.157.90.66.148.sslip.io/`).
2. Open `/`, `/pricing`, `/features`, `/features/reservations`, `/about`, `/manual-usuario` (or locale manual route).
3. In each nav brand: expect the orange four-square Satisfecho logo (same as favicon), not a solid purple-to-orange rounded square. Optional: `document.querySelectorAll('[data-testid="satisfecho-brand-mark"]').length >= 1` and `img.src` ends with `/favicon.svg`.
4. Brand link still goes to `/`; layout does not overflow on mobile width.
5. Smoke: `BASE_URL=… npm run test:landing-version --prefix front` and/or `test:pricing` / `test:features` / `test:about` (set `PUPPETEER_EXECUTABLE_PATH` to a local Chromium if needed).
6. `docker logs --since 10m pos-front` shows clean rebuild (no Application bundle generation failed / TS errors).

## Test report

1. **Date/time (UTC):** start 2026-11-30T15:37:28Z; end 2026-11-30T15:39:42Z. Log window: `docker logs --since 15m pos-front`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay already running); HAProxy host `http://127.0.0.1:14202`, Puppeteer internal `http://haproxy:4202` via `pos-node-chrome:local` on `pos2_net` (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium`). Branch `development` @ `315ff8d15`. Host snap Chromium unusable for Puppeteer as root (process singleton); stock smokes broken on host because repo `.env` is a directory - container path used instead.
3. **What was tested:** Public marketing nav brand mark uses `/favicon.svg` four-square orange logo; no old `*-nav__mark` gradient; brand link `/`; mobile no overflow; landing/pricing/features/about smokes; front rebuild; contrast of brand text + decorative logo.
4. **Results:**
   - Pages HTTP 200 (`/`, `/pricing`, `/features`, `/features/reservations`, `/about`, `/manual-usuario`) - **PASS** - curl host 14202 all 200; favicon.svg 200 with `#FF6B35`.
   - Brand mark on each nav (`data-testid="satisfecho-brand-mark"`, src `/favicon.svg`, natural load, alt empty + aria-hidden) - **PASS** - `tmp/test-460-brand.mjs` OVERALL_PASS; count=1 per page; no `*-nav__mark` nodes.
   - Brand link href `/` - **PASS** - all six pages.
   - Mobile width (375) no horizontal overflow - **PASS** - scrollW=clientW=375 on all pages.
   - Smoke `test-landing-version` (LANDING_VERSION_ONLY) - **PASS** - version footer + Restaurant Demo card.
   - Smoke `test-pricing` / `test-features` / `test-about` - **PASS** - all RESULT OK (see `tmp/test-460-smokes.log`).
   - Front rebuild clean for #460 surface - **PASS** - latest `Application bundle generation complete` at 15:37:16Z. Earlier transient TS errors (window/URL, disclaimerMode) from concurrent other edits recovered before this window's end; not attributable to the brand-mark change.
   - Contrast - **PASS** - brand text "Satisfecho" ~20:1 on dark marketing nav / ~15:1 on manual light nav (WCAG AA). Decorative logo `#FF6B35` ~7.4:1 on dark; ~2.65:1 on manual light nav (below 3:1 UI chrome ideal) but mark is aria-hidden/decorative and paired with high-contrast brand text; canonical production favicon color reused as required.
5. **Overall:** **PASS**
6. **Product owner feedback:** Marketing pages now show the real Satisfecho four-square mark instead of the old gradient square, which matches the favicon/tables brand. Nav stays usable on phone width and smokes for landing/pricing/features/about are green. Safe to close from a product view; optional follow-up could darken the stroke on light-only chrome if designers want stricter 3:1 on the decorative mark alone.
7. **URLs tested:**
   1. http://127.0.0.1:14202/ (curl) / http://haproxy:4202/ (Puppeteer)
   2. http://127.0.0.1:14202/pricing / http://haproxy:4202/pricing
   3. http://127.0.0.1:14202/features / http://haproxy:4202/features
   4. http://127.0.0.1:14202/features/reservations / http://haproxy:4202/features/reservations
   5. http://127.0.0.1:14202/about / http://haproxy:4202/about
   6. http://127.0.0.1:14202/manual-usuario / http://haproxy:4202/manual-usuario
   7. http://127.0.0.1:14202/favicon.svg
8. **Relevant log excerpts:**
```
Application bundle generation complete. [2.984 seconds] - 2026-11-30T15:37:16.022Z
>>> RESULT: Landing page shows version and demo restaurant card.
>>> RESULT: /pricing loads with QR free tier, support pricing, live saas/config price, trial, and self-host tier.
>>> RESULT: /features loads with hero, categories, nav/CTA, and /features/reservations detail page.
>>> RESULT: /about loads; footer About link works; Amvara Consulting S.L. visible.
OVERALL_PASS (brand mark script, 6/6 pages)
```
