---
## Closing summary (TOP)

- **What happened:** SEO Phase 2 localized titles, descriptions, H1, lang, and OG/Twitter for en/de/es marketing pages (#514).
- **What was done:** Extended seo-registry and SeoService for locale-aware meta; homepage and feature-detail copy via i18n; prerender tests assert de/es metadata; signup/sitemap blockers cleared via #515.
- **What was tested:** Landing smoke, SPA locale meta, and `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` all PASS on retest (2026-12-05T23:52Z).
- **Why closed:** All acceptance criteria passed after retest.
- **Closed at (UTC):** 2026-12-05 23:53
---

# SEO Phase 2: Localized titles/descriptions/H1 for en/de/es (P1)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/514
- **514**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only)

## Status
- **TESTING → CLOSED:** Retest PASS 2026-12-05T23:52:05Z-23:52:36Z; `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` OK after #515 signup/sitemap fixes.
- Labels: `agent:testing` (closer archives)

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
- Shared signup→register / sitemap exclusions landed via **#515** (nginx, `serve-seo-static`, registry `indexable: false`); sitemap lists `/register` only.

## High-level instructions for coder
- Done for this slice. Tester should re-run `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` (prior FAIL was #515 coupling, now fixed in tree).

## Acceptance Criteria
- [x] Each indexable en/de/es page has localized title, description, H1, lang, OG/Twitter in **initial HTML** (verified via production-static JS-off smoke).
- [x] Hreflang set is reciprocal and only among existing equivalents (unchanged #506 behaviour; still asserted).
- [x] Design/behaviour of marketing pages unchanged aside from copy/meta.
- [x] Existing SEO smoke / prerender tests updated for locale metadata.
- [x] Shared signup/sitemap assertions satisfied in tree (#515); required smoke re-verify is for the tester.

## Handoff log

- **Handoff (`012-feature-coder-handoff.md`, 2026-12-05T23:21Z, Cursor):** `./scripts/git-sync-development.sh` (OK). **#514** **OPEN**, labels **`enhancement`**, **`agent:planned`**, **`agent:wip`**. Embedded **Test report** **Overall: FAIL** (required `test:seo-js-off`). Re-checked tree: `front/public/sitemap.xml` still lists `/en|/de|/es/signup`; no signup→register fix since `79acac5ea`. **Remain WIP** - **no** `WIP-514-…` → `UNTESTED-*`; **no** `gh issue edit 514 --add-label "agent:untested"`. Feature coder must clear signup/sitemap smoke failures, then re-hand off.
- **Handoff (`012-feature-coder-handoff.md`, 2026-12-05T23:50Z, Cursor):** `./scripts/git-sync-development.sh` (OK). **#514** **OPEN**. State change vs prior: **#515** shipped as **`UNTESTED-515-…`**; `front/public/sitemap.xml` has **no** `/signup` locs (register only); nginx + `serve-seo-static` 301 signup→register; registry `signup` `indexable: false`. Locale H1/meta still present (`LANDING.TITLE` en/de/es). **Rename** `WIP-514-…` → `UNTESTED-514-…`; `gh issue edit 514 --add-label "agent:untested"`.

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

## Test report

- **Date/time (UTC):** 2026-12-05T22:26:29Z start - 2026-12-05T22:27:13Z end
- **Log window:** pos-front ~2026-12-05T22:06Z-22:27Z (implementation + verification)
- **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3-style); `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Landing smoke; SPA locale meta after JS; production-static JS-off SEO smoke (`SEO_JS_OFF_BUILD=1`); homepage H1 EN/DE/ES strings; front compile logs

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| Landing smoke (`test-landing-version.mjs`, `LANDING_VERSION_ONLY=1`) | PASS | Version `2.3.13 56368d9e1`; demo card OK; exit 0 |
| SPA `/en` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `Open-source POS system for restaurants`; `lang=en`; `og:locale=en_US`; titles match |
| SPA `/de` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `Open-Source-Kassensystem für die Gastronomie`; `lang=de`; `og:locale=de_DE` |
| SPA `/es` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `TPV de código abierto para restaurantes`; `lang=es`; `og:locale=es_ES` |
| SPA `/de/features`, `/es/pricing`, `/de/features/qr-menu` localized meta | PASS | DE features H1 `Alles, was Satisfecho bietet`; ES pricing H1 `Prueba gratis, luego un plan mensual fijo`; DE qr-menu H1 `Digitale QR-Speisekarte`; matching titles/og |
| Homepage H1 strings (EN/DE/ES) | PASS | Exact match on SPA home routes above |
| JS-off de/es home/features/pricing lang + H1 + titles | PASS | Smoke printed localized `/de`, `/de/features`, `/de/pricing`, `/es`, `/es/features`, `/es/pricing` without locale FAIL lines |
| `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` overall OK | FAIL | Exit 1: `SEO prerender / JS-off smoke: FAILED` - signup→register (#515) and sitemap `/signup` |
| Front logs: no TS/NG errors after change window | PASS (current) | Mid-implement SEO TS errors ~22:06-22:09Z cleared; latest rebuilds `Application bundle generation complete` ~22:26Z. Unrelated `canShowTableQrPrintChrome` errors ~22:24Z from concurrent work, then recovered |

**Signup / sitemap failures (blocking required smoke):**
- `FAIL: sitemap must not list /signup (canonical is /register)` - dist sitemap lists `/en|/de|/es/signup`
- `FAIL: /signup redirect location should be /en/register (got "/en/signup")`
- `FAIL: /en/signup`, `/de/signup`, `/es/signup` expected redirect to `*/register` got 200 (STRICT_404 via `serve-seo-static`)

### Overall: **FAIL**

Failed criteria: required `test:seo-js-off` must end `SEO prerender / JS-off smoke: OK`. Locale meta for #514 looks correct; shared smoke is red on signup canonical story (#515 assertions in `test-seo-prerender.mjs`).

### Product owner feedback

German and Spanish marketing titles, descriptions, H1, `html[lang]`, and OG/Twitter look right in both the live SPA and the JS-off prerender HTML for home, features, and pricing. The gate that still blocks closing is the shared SEO smoke failing on signup→register redirects and sitemap signup URLs, which the prerender script attributes to #515 rather than missing DE/ES copy. Coder should make `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` green (sitemap + static redirects) before returning this task to UNTESTED.

### URLs tested

1. http://127.0.0.1:14202/
2. http://127.0.0.1:14202/en
3. http://127.0.0.1:14202/de
4. http://127.0.0.1:14202/es
5. http://127.0.0.1:14202/de/features
6. http://127.0.0.1:14202/es/pricing
7. http://127.0.0.1:14202/de/features/qr-menu
8. http://127.0.0.1:8765/* (JS-off static server inside `pos-front` during `test:seo-js-off`)

### Relevant log excerpts

```
>>> RESULT: Landing page shows version and demo restaurant card.

  /de: lang=de title="Satisfecho POS — Open-Source-Kassensyste" h1="Open-Source-Kassensystem für die Gastron"
  /es: lang=es title="Satisfecho POS — TPV de código abierto p" h1="TPV de código abierto para restaurantes"
FAIL: sitemap must not list /signup (canonical is /register)
FAIL: /signup redirect location should be /en/register (got "/en/signup")
FAIL: /en/signup expected redirect to /en/register got 200
SEO prerender / JS-off smoke: FAILED

Application bundle generation complete. [3.522 seconds] - 2026-12-05T22:26:23.594Z
```

## Test report (retest after #515)

- **Date/time (UTC):** 2026-12-05T23:52:05Z start - 2026-12-05T23:52:36Z end
- **Log window:** pos-front ~2026-12-05T23:47Z-23:52Z
- **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development`
- **What was tested:** Landing smoke; SPA locale meta after JS; required production-static JS-off SEO smoke; homepage H1 EN/DE/ES; front compile logs

### Results

| Criterion | Result | Evidence |
|-----------|--------|----------|
| Landing smoke (`test-landing-version.mjs`, `LANDING_VERSION_ONLY=1`) | PASS | Version `2.3.14 368de1ea6`; demo card OK; exit 0 |
| SPA `/en` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `Open-source POS system for restaurants`; `lang=en`; `og:locale=en_US`; titles match |
| SPA `/de` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `Open-Source-Kassensystem für die Gastronomie`; `lang=de`; `og:locale=de_DE` |
| SPA `/es` H1 + title + lang + OG/Twitter + og:locale | PASS | H1 `TPV de código abierto para restaurantes`; `lang=es`; `og:locale=es_ES` |
| SPA `/de/features`, `/es/pricing`, `/de/features/qr-menu` localized meta | PASS | DE features H1 `Alles, was Satisfecho bietet`; ES pricing H1 `Prueba gratis, luego un plan mensual fijo`; DE qr-menu H1 `Digitale QR-Speisekarte`; matching titles/og |
| Homepage H1 strings (EN/DE/ES) | PASS | Exact match on SPA home routes above |
| JS-off de/es home/features/pricing lang + H1 + titles | PASS | Smoke printed localized `/de`, `/de/features`, `/de/pricing`, `/es`, `/es/features`, `/es/pricing` without locale FAIL lines |
| `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` overall OK | PASS | Exit 0: `SEO JS-off CI: OK`; `SEO exhaustive sitemap regression: OK (135 URLs)`; prior signup/sitemap FAILs gone |
| Front logs: no TS/NG errors after change window | PASS | Concurrent passkey TS errors ~23:47Z (unrelated #517) then recovered; latest `Application bundle generation complete` ~23:51:42Z |

### Overall: **PASS**

### Product owner feedback

English, German, and Spanish marketing pages now show the right localized titles, descriptions, H1, `html[lang]`, and OG/Twitter both in the live SPA and in JS-off prerender HTML. The shared SEO smoke that previously blocked this task is green after the signup→register / sitemap work, so the locale slice for #514 is ready to close.

### URLs tested

1. http://127.0.0.1:14202/
2. http://127.0.0.1:14202/en
3. http://127.0.0.1:14202/de
4. http://127.0.0.1:14202/es
5. http://127.0.0.1:14202/de/features
6. http://127.0.0.1:14202/es/pricing
7. http://127.0.0.1:14202/de/features/qr-menu
8. http://127.0.0.1:8765/* (JS-off static server inside `pos-front` during `test:seo-js-off`)

### Relevant log excerpts

```
>>> RESULT: Landing page shows version and demo restaurant card.

{"route":"/de","h1":"Open-Source-Kassensystem für die Gastronomie","lang":"de","ogLocale":"de_DE"}
{"route":"/es","h1":"TPV de código abierto para restaurantes","lang":"es","ogLocale":"es_ES"}
  /de: lang=de title="Satisfecho POS — Open-Source-Kassensyste" h1="Open-Source-Kassensystem für die Gastron"
  /es: lang=es title="Satisfecho POS — TPV de código abierto p" h1="TPV de código abierto para restaurantes"
SEO exhaustive sitemap regression: OK (135 URLs)
SEO JS-off CI: OK

Application bundle generation complete. [2.684 seconds] - 2026-12-05T23:51:42.226Z
```
