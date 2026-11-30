# Public Satisfecho logo on marketing pages (#460)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/460
- **460**

## Status
- **UNTESTED** - implementation complete; awaiting tester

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
