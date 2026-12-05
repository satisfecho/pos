---
## Closing summary (TOP)

- **What happened:** Issue #506 delivered locale marketing URLs (`/en` `/de` `/es`) with reciprocal hreflang and x-default to `/en`.
- **What was done:** Implemented locale routes/guards, SeoService canonical + hreflang, marketing nav/language picker, prerender/sitemap/robots updates, and prod nginx redirect behavior; docs and changelog updated.
- **What was tested:** Landing smoke PASS; Puppeteer hreflang reciprocity PASS on `/`, `/en`, `/de`, `/en/features`, legacy `/features`; sitemap and robots locale checks PASS; prod JS-off prerender N/A on ng serve (documented). Overall PASS.
- **Why closed:** All acceptance criteria passed; tester overall PASS (2026-12-05T14:55:20Z).
- **Closed at (UTC):** 2026-12-05 14:55
---

# SEO: locale marketing URLs + hreflang

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/506
- **506**
- **Epic:** #502

## Status
- **testing complete** - overall PASS (2026-12-05T14:55:20Z)
- Human decisions on #506 (2026-12-05): `/en/` default for crawlers; browser locale for best match among en|de|es.
- Defaults for remaining gates: legacy unprefixed marketing → preferred locale in Angular (prod nginx 301 → `/en/…`); core marketing pages with existing i18n go live for all three locales.

## Problem / goal
Locale paths /de /en /es + reciprocal hreflang (and x-default → /en).

## What was implemented
- `front/src/app/seo/marketing-locale.ts` + guards: `/{en|de|es}/…` routes; `/` and legacy paths redirect by browser preference (default `en`).
- `SeoService`: localized canonical + reciprocal `<link rel="alternate" hreflang>` (+ x-default).
- Marketing nav/footer/`mktLink` pipe; language picker navigates SEO locales on marketing pages.
- Prerender routes × 3 locales (`app.routes.server.ts`); sitemap generator emits locale URLs + xhtml hreflang; robots Allow includes locale prefixes.
- Prod nginx / `serve:seo-static`: Accept-Language 302 on `/`; 301 legacy marketing → `/en/…`.
- Docs: `docs/0055-public-seo.md`, `docs/seo-audit-baseline.md`, `llms.txt`, changelog.

## High-level instructions for coder
- Done for this slice.

## Acceptance Criteria
- [x] Human decision recorded on #506
- [x] Implement + tests for hreflang reciprocity

## Testing instructions

1. **App up** on HAProxy (e.g. `http://127.0.0.1:14202` amvara3 or local 4202).
2. **Landing smoke:**
   ```bash
   PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 node front/scripts/test-landing-version.mjs
   ```
   Expect PASS (follows `/` → `/en` or other preferred locale).
3. **Locale + hreflang (browser):** Open `/en`, `/de`, `/en/features`, and legacy `/features`. Confirm canonical is locale-prefixed; head has `hreflang` for `en`, `de`, `es`, and `x-default` pointing at `/en/…`.
4. **Sitemap:** `curl -s "$BASE_URL/sitemap.xml" | grep -E '/en/pricing|hreflang="x-default"|hreflang="de"'` should match (after `npm run generate:sitemap` / rebuild).
5. **Prod-like prerender (after image rebuild / nginx):**
   `BASE_URL=… STRICT_404=1 npm run test:seo-prerender --prefix front`
   (JS-off H1 on `/en` etc.; nginx 302 on `/`. Dev `ng serve` will not satisfy JS-off prerender checks.)
6. **Front logs:** `docker logs --since 10m pos-front` - no TS/NG compile errors.

## Notes
- Labels: enhancement, agent:wip → tester moves to testing/closed.
- Meta titles stay English registry copy for now; body copy follows URL locale via ngx-translate.
- Coder verified: front build OK; landing smoke PASS; Puppeteer hreflang reciprocity on `/`, `/en`, `/en/features`, `/de`, `/features`.

## Test report

1. **Date/time (UTC):** start 2026-12-05T14:54:32Z; end 2026-12-05T14:55:20Z. Log window: `docker logs --since 30m pos-front` (mid-implement TS errors ~14:34Z resolved; successful rebuild 14:37:15Z; no errors during test window).
2. **Environment:** amvara3 stack `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay as deployed); HAProxy `http://127.0.0.1:14202`; branch `development`; `ng serve` (not prod nginx prerender).
3. **What was tested:** Landing smoke; browser canonical + reciprocal hreflang on `/en`, `/de`, `/en/features`, legacy `/features`; sitemap locale + hreflang; robots Allow locale prefixes; front compile health; prerender script attempted (expected N/A on ng serve).
4. **Results:**
   - Landing smoke (`LANDING_VERSION_ONLY=1`): **PASS** - version `2.3.9 3ac52c4b1`, demo restaurant card OK.
   - Locale + hreflang (Puppeteer): **PASS** - all four paths locale-prefixed canonical; `en`/`de`/`es`/`x-default` present; x-default → `/en…`; `/features` client-redirects to `/en/features`.
   - Sitemap grep `/en/pricing|hreflang="x-default"|hreflang="de"`: **PASS** - HTTP 200; matches present (e.g. `/en/pricing` loc + de/x-default alternates).
   - robots.txt locale Allow: **PASS** - Allow lines for `/en`, `/de`, `/es` and localized marketing paths.
   - Prod-like prerender (`STRICT_404=1 test-seo-prerender`): **N/A** - failed as empty SPA shell / no nginx 302 on `/` (task notes: Dev `ng serve` will not satisfy JS-off prerender). Not treated as product fail on this stack.
   - Front logs (test window): **PASS** - no TS/NG errors after 14:37:15Z successful bundle; earlier ~14:34 mid-edit failures historical only.
   - Contrast: **N/A** - routing/SEO meta only; no colour/chrome change.
5. **Overall:** **PASS**
6. **Product owner feedback:** Locale marketing URLs and reciprocal hreflang behave correctly in the live SPA, including legacy `/features` → `/en/features`. Sitemap and robots already advertise the three locales. JS-off/nginx prerender still needs a prod-like (or `serve:seo-static`) target before claiming crawler HTML parity.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/en
   3. http://127.0.0.1:14202/de
   4. http://127.0.0.1:14202/en/features
   5. http://127.0.0.1:14202/features → http://127.0.0.1:14202/en/features
   6. http://127.0.0.1:14202/sitemap.xml
   7. http://127.0.0.1:14202/robots.txt
8. **Relevant log excerpts:**
   ```
   Application bundle generation complete. [3.268 seconds] - 2026-12-05T14:37:15.887Z
   Page reload sent to client(s).
   ```
   Landing smoke: `Version element text: 2.3.9 3ac52c4b1 …` / `RESULT: Landing page shows version and demo restaurant card.`
   Hreflang sample `/en/features`: canonical `/en/features`; alts en/de/es + x-default → `/en/features`.
