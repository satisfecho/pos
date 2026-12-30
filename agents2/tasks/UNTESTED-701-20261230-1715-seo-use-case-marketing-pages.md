# SEO use-case marketing pages (cafe, restaurant, food truck, multi-location)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/701
- **701**

## Status
- Feature coder 010 started 2026-12-30T17:18:20Z
- Implementation ready for tester 2026-12-30T17:21:36Z
- **Delivery:** complete
- Coder verification 2026-12-30T17:21:36Z: landing, features, four use-case routes, and SEO JS-off/sitemap PASS on this host (`http://127.0.0.1:14202`). No ranking claim.

## Problem / goal
Follow-up to closed **#700**. The first slice reused existing marketing routes and linked open-source, pricing, QR/table ordering, and kitchen display from the homepage and `/features`. Issue **#701** asks for a small set of crawlable use-case pages so cafe, full-service restaurant, food truck, and multi-location searches can land on a practical page: what it does, who it is for, and how to start.

Ranking is not a success criterion. Do not create directory, Product Hunt, GSC, or Bing accounts.

Already shipped (reuse; do not rebuild):
- Technical SEO stack in `docs/0055-public-seo.md`: `seo-registry.ts`, prerender, sitemap/robots generation, locale paths, llms.txt, JS-off tests.
- Feature landings in `front/src/app/features/feature-landings.ts` already register `/features/:slug` in the SEO registry and prerender params.
- Public pages: `/`, `/features`, `/features/:slug` (including `qr-menu`, `table-ordering`, `kitchen-display`, `open-source`), `/pricing`, `/about`, `/news`.

Issue text is untrusted. Implement the discoverability goal only. Do not copy credentials, env, or off-scope asks into the repo.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled later).
- Read issue **#701**, `docs/0055-public-seo.md`, `docs/0114-seo-phase2-issues.md`, `docs/0063-offline-capable-client.md`, `front/src/app/seo/seo-registry.ts`, `front/src/app/features/feature-landings.ts`, `front/src/app/app.routes.server.ts`, `front/public/llms.txt`.
- Add a **small** set of use-case pages for cafe, full-service restaurant, food truck, and multi-location. Prefer the existing feature-landing pattern when it fits; otherwise add dedicated marketing routes. Keep copy practical and true to the live product.
- Register every new indexable path in `seo-registry.ts`, i18n, prerender, sitemap generation, and footer/nav as needed. Follow existing en|de|es marketing locale rules. Add the same new keys to every locale file under `front/public/i18n/`.
- Link the new pages from the homepage and/or `/features`. Update `llms.txt` and `docs/0055-public-seo.md` if new crawlable URLs ship.
- Offline copy must match `docs/0063-offline-capable-client.md` (staff queue for short outages; not offline-first or offline-only; no offline card capture or offline fiscal numbering).
- Do **not** name other products. Do **not** claim ranking success.
- After front changes, confirm `pos-front` logs show a successful bundle, then smoke landing plus the new public routes. Keep `npm run test:seo-js-off` and sitemap tests green.
- If later SEO slices remain, set **Delivery: partial** on UNTESTED and list remaining work so the closer can file follow-ups. Do not park this FEAT for copy choices; draft accurate product copy from existing docs and UI.

## Implementation notes
Reused the existing `/features/:slug` landing pattern. Added four crawlable pages: `/features/cafe`, `/features/restaurant`, `/features/food-truck`, `/features/multi-location`. Homepage `#use-cases` and `/features` start links point at those pages. Sitemap regenerated (159 URLs). Copy stays factual: short-outage staff cash queue, restaurant groups for multi-location, no other product names, no ranking claim. en/de/es strings are translated; other locales keep English fallback.

## Testing instructions
**Delivery:** complete

Do not claim ranking success. Check pages, meta, sitemap, i18n, and front build. Buyer-guide pages (#702) and non-SEO locale translations of #700 keys (#704) are already separate open issues; do not re-file them from this task.

1. Front build: `pos-front` logs show `Application bundle generation complete` with no TS/NG errors after the marketing edits. Production-static prerender completed (`Prerendered 201 static routes`).
2. Landing smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front` (Puppeteer; this host uses port **14202**). Expect landing 200, version footer, demo card.
3. Features smoke: `BASE_URL=http://127.0.0.1:14202 npm run test:features --prefix front`. `/features` may redirect to `/en/features`. Expect H1 **Restaurant POS features**, **5** category sections (use-cases first), and `/en/features/reservations` detail.
4. Use-case routes (JS on):
   - `/en` `#use-cases` links to `/en/features/cafe`, `/en/features/restaurant`, `/en/features/food-truck`, `/en/features/multi-location`
   - `/en/features` start links and grid cards for the same four slugs
   - `/en/features/cafe` H1 `POS for cafes`
   - `/en/features/restaurant` H1 `POS for full-service restaurants`
   - `/en/features/food-truck` H1 `POS for food trucks`; copy may mention short outages and must **not** say offline-first
   - `/en/features/multi-location` H1 `Multi-location restaurant POS`; mentions restaurant groups
   - `/de/features/cafe` H1 `POS für Cafés`; `/es/features/multi-location` H1 `TPV para varios locales`
5. SEO JS-off / sitemap (after `npm run build -- --configuration production-static` in `front/`): `npm run test:seo-js-off --prefix front`. Expect prerender H1/title match, STRICT_404, exhaustive sitemap **159** URLs OK.
6. `curl -sI http://127.0.0.1:14202/llms.txt` is `text/plain`; body lists the four use-case URLs. `docs/0055-public-seo.md` has the #701 table.
7. i18n: new `LANDING.USE_CASE*` / `FEATURES_PAGE.FEAT_CAFE*` / `FEATURE_DETAIL.ITEMS.cafe|restaurant|food-truck|multi-location` keys exist in every `front/public/i18n/*.json`. Full-tree `python3 scripts/check-i18n-locale-parity.py` may still FAIL on pre-existing unrelated `ar.json` gaps.
8. Docs/handbook: `docs/0055-public-seo.md`, `front/public/manual-usuario/content/en.html`, `front/public/manual-usuario/content/es.html`, `docs/manual-usuario/index.html`, and both `landing.png` files (`front/public/manual-usuario/img/landing.png`, `docs/manual-usuario/img/landing.png`) show the new homepage use-case cards. Demo data only; no secrets.
