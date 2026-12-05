# SEO Phase 2: Localized titles/descriptions/H1 for en/de/es (P1)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/514
- **514**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only)

## Status
- **Implemented** on `development` (2026-12-05T22:11:25Z)
- Labels: `agent:wip` (ready for tester → `agent:untested`)

## Problem / goal
Fully localize SEO metadata and visible marketing copy for indexable pages in **English, German, and Spanish**. Extends registry from #504 / locales from #506. Do **not** rebuild prerender architecture or redesign marketing layouts.

Docs: `docs/0114-seo-phase2-issues.md`, `docs/0055-public-seo.md`.

## What was implemented
- Extended `seo-registry.ts` with per-locale `localized.de` / `localized.es` title, description, and H1 for static marketing shells; `resolveSeoCopy()` helper.
- `SeoService`: locale-aware title/description/OG/Twitter; `html[lang]`; `og:locale` (+ alternates); keep locale meta under dev/staging noindex; defer feature-detail title/description to i18n on `/de|/es`.
- Homepage H1 (required): EN / DE / ES product-oriented strings via `LANDING.TITLE` (all shipped UI locales updated; accent optional).
- Feature detail: document title/description from `FEATURE_DETAIL` HERO_TITLE / HERO_SUBTITLE per URL locale.
- `test-seo-prerender.mjs`: asserts de/es title, description, H1, `html lang`, OG/Twitter, `og:locale` for home/features/pricing.
- Docs note in `docs/0055-public-seo.md`.

## High-level instructions for coder
- Done for this slice.

## Acceptance Criteria
- [x] Each indexable en/de/es page has localized title, description, H1, lang, OG/Twitter in **initial HTML** (verified via production-static JS-off smoke).
- [x] Hreflang set is reciprocal and only among existing equivalents (unchanged #506 behaviour; still asserted).
- [x] Design/behaviour of marketing pages unchanged aside from copy/meta.
- [x] Existing SEO smoke / prerender tests updated for locale metadata.

## Testing instructions

1. **App up** (HAProxy e.g. `http://127.0.0.1:14202` or local 4202).
2. **Landing smoke:**
   ```bash
   PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 node front/scripts/test-landing-version.mjs
   ```
3. **SPA locale meta (after JS):** open `/en`, `/de`, `/es`, `/de/features`, `/es/pricing`, `/de/features/qr-menu`. Expect localized H1 + document title + `html[lang]` + matching `og:title` / `twitter:title` / `og:locale`.
4. **JS-off prerender (required for accept):**
   ```bash
   cd front && SEO_JS_OFF_BUILD=1 npm run test:seo-js-off
   ```
   Expect `SEO prerender / JS-off smoke: OK` including de/es home/features/pricing lang + H1 + titles.
5. **Homepage H1 strings:** EN `Open-source POS system for restaurants`; DE `Open-Source-Kassensystem für die Gastronomie`; ES `TPV de código abierto para restaurantes`.
6. **Front logs:** `docker logs --since 10m pos-front` - no TS/NG compile errors after the change window.
