# SEO use-case marketing pages (cafe, restaurant, food truck, multi-location)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/701
- **701**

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
