---
## Closing summary (TOP)

- **What happened:** Issue #701 asked for crawlable use-case pages so cafe, full-service restaurant, food truck, and multi-location searches can land on a practical Satisfecho page.
- **What was done:** Reused `/features/:slug` landings for `/features/cafe`, `/features/restaurant`, `/features/food-truck`, and `/features/multi-location`; homepage `#use-cases` and `/features` link to them; sitemap, prerender, `llms.txt`, and `docs/0055-public-seo.md` were updated. Copy stays factual (short-outage staff queue, restaurant groups) with no other product names and no ranking claim. Implementation commit `edfbfb269`; tester close `1a32e631a`.
- **What was tested:** Tester PASS on shared-dev: front bundle and prerender, landing and `/features` smokes, use-case H1s and links on `/en` `/de` `/es`, SEO JS-off/sitemap, `llms.txt`, i18n keys, handbook screenshots, and card contrast.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All #701 acceptance criteria passed; tester overall PASS. Buyer-guide pages (#702) and extra-locale translations (#704) stay on their own already-open issues from parent #700.
- **Closed at (UTC):** 2026-12-30 17:44
---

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

## Test report

### Date/time (UTC) and log window
- Start: **2026-12-30T17:40:22Z**
- End: **2026-12-30T17:42:18Z**
- Log window: **2026-12-30T17:18:00Z** – **2026-12-30T17:42:18Z**

### Environment
- Branch: `development` at `a68af10c3` (includes later #702 / #704 commits on the same tree)
- Compose: `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`
- Shared-dev `BASE_URL`: `http://127.0.0.1:14202`
- Puppeteer: `ghcr.io/puppeteer/puppeteer` + container Chrome, `HEADLESS=1`
- Production-static rebuild: `docker exec -w /app pos-front npm run build -- --configuration production-static`
- SEO static server: `http://127.0.0.1:8765`

### What was tested
- Front `ng serve` bundle after marketing edits; production-static prerender
- Landing version smoke and `/features` smoke
- Use-case routes, H1s, internal links, honest food-truck offline copy (JS on, `/en` `/de` `/es`)
- SEO JS-off / STRICT_404 / exhaustive sitemap after production-static
- `/llms.txt` content-type and the four use-case URLs
- i18n locale presence for the new use-case keys
- Listed docs/handbook paths and `landing.png`
- Contrast of new homepage use-case cards (title + muted body)

### Results
- **PASS** — `pos-front` logs: `Application bundle generation complete` at 17:18:45Z through 17:39:10Z; no TS/NG build failure (routine NG8113 unused-translate warnings only). Production-static: `Prerendered 213 static routes` and `Application bundle generation complete` at 17:41:20Z. Count is 213 rather than the #701-only 201 because later #702 buyer-guide routes are already on this `development` tree (4 slugs × 3 locales).
- **PASS** — Landing smoke: HTTP 200, version footer `2.3.171`, demo card **Restaurant Demo**, branded QR. `LANDING_VERSION_ONLY=1`.
- **PASS** — Features smoke: `/features` redirected into locale marketing; H1 **Restaurant POS features**; **6** category sections with **use-cases first** (buyer-guides is the later #702 section); `/en/features/reservations` detail **Online reservations**.
- **PASS** — `/en` `#use-cases` links to `/en/features/cafe`, `/en/features/restaurant`, `/en/features/food-truck`, `/en/features/multi-location`.
- **PASS** — `/en/features` start links and grid cards for the same four slugs.
- **PASS** — Detail H1s: `POS for cafes`; `POS for full-service restaurants`; `POS for food trucks`; `Multi-location restaurant POS`. Food-truck copy mentions short outages and does **not** say offline-first. Multi-location copy mentions restaurant groups.
- **PASS** — `/de/features/cafe` H1 `POS für Cafés`; `/es/features/multi-location` H1 `TPV para varios locales`.
- **PASS** — `npm run test:seo-js-off`: prerender H1/title match for the four use-case routes, STRICT_404 OK, exhaustive sitemap **171** URLs OK. Count is 171 rather than the #701-only 159 because later #702 added 12 locale URLs. The four use-case paths are present for en/de/es. No ranking claim.
- **PASS** — `curl -sI http://127.0.0.1:14202/llms.txt` → `content-type: text/plain`; body lists cafe, restaurant, food-truck, and multi-location URLs. `docs/0055-public-seo.md` has the #701 table.
- **PASS** — New `LANDING.USE_CASE*` / `FEATURES_PAGE.FEAT_CAFE*` / `FEATURE_DETAIL.ITEMS.cafe|restaurant|food-truck|multi-location` keys exist in every locale file (60 matching leaves checked; 0 missing). Full-tree `check-i18n-locale-parity.py` still **FAIL** on 31 pre-existing unrelated `ar.json` gaps (instructions allow this).
- **PASS** — Docs/handbook paths exist. `en.html` / `es.html` / `docs/manual-usuario/index.html` describe the homepage use-case links. Both `landing.png` files show the four use-case cards; demo POS mock only; no secrets.
- **PASS** — Use-case card contrast on the dark landing: title `#fafafa` ≈ **20.1:1**; muted body `rgba(250,250,250,0.62)` ≈ **7.6:1**. Live screenshots readable.

### Overall
**PASS**

### Delivery
**complete**

### Product owner feedback
Cafe, restaurant, food-truck, and multi-location searches can now land on practical public pages that say what Satisfecho does, who it is for, and how to start. Homepage and `/features` links, prerender, sitemap, and `llms.txt` match that slice. Copy stays factual about short-outage staff cash queue and restaurant groups, without naming other products or claiming rankings.

### URLs tested
1. `http://127.0.0.1:14202/`
2. `http://127.0.0.1:14202/en`
3. `http://127.0.0.1:14202/api/health`
4. `http://127.0.0.1:14202/features` (via `test:features`; landed on locale `/features`)
5. `http://127.0.0.1:14202/en/features`
6. `http://127.0.0.1:14202/en/features/reservations`
7. `http://127.0.0.1:14202/en/features/cafe`
8. `http://127.0.0.1:14202/en/features/restaurant`
9. `http://127.0.0.1:14202/en/features/food-truck`
10. `http://127.0.0.1:14202/en/features/multi-location`
11. `http://127.0.0.1:14202/de/features/cafe`
12. `http://127.0.0.1:14202/es/features/multi-location`
13. `http://127.0.0.1:14202/llms.txt`
14. `http://127.0.0.1:14202/sitemap.xml`
15. `http://127.0.0.1:8765/en` (and SEO JS-off / sitemap crawl of prerendered marketing URLs on `:8765`)

### Relevant log excerpts (last section)
```
# pos-front (ng serve)
Application bundle generation complete. [0.475 seconds] - 2026-12-30T17:39:05.585Z
Application bundle generation complete. [1.292 seconds] - 2026-12-30T17:39:10.726Z

# production-static (pos-front)
Prerendered 213 static routes.
Application bundle generation complete. [12.892 seconds] - 2026-12-30T17:41:20.296Z

# landing smoke
Version element text: 2.3.171 ...
OK: One restaurant card titled "Restaurant Demo"

# features smoke
Hero title: Restaurant POS features
Category sections: 6
Detail hero: Online reservations

# SEO JS-off
  /en/features/cafe: status=200 title="POS for cafes — Satisfecho" h1="POS for cafes"
  /en/features/restaurant: ... h1="POS for full-service restaurants"
  /en/features/food-truck: ... h1="POS for food trucks"
  /en/features/multi-location: ... h1="Multi-location restaurant POS"
SEO prerender / JS-off smoke: OK
SEO exhaustive sitemap regression: OK (171 URLs)
SEO JS-off CI: OK

# i18n
ar MISSING missing=31 (pre-existing; none of the new #701 use-case keys)
FAIL: one or more locales miss keys present in en.json
```

