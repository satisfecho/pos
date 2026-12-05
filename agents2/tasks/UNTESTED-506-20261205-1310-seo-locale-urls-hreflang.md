# SEO: locale marketing URLs + hreflang

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/506
- **506**
- **Epic:** #502

## Status
- **implemented** - awaiting tester (UNTESTED)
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
