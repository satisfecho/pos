# Public SEO and discoverability (satisfecho.de)

Short note for marketing / public surfaces of the Angular SPA (`front/`). Brand search tip: prefer **"Satisfecho POS"** / **"open-source restaurant POS"** (Spanish "satisfecho" is a common word and unrelated).

Related issues: [#307](https://github.com/satisfecho/pos/issues/307), [#501](https://github.com/satisfecho/pos/issues/501), [#502](https://github.com/satisfecho/pos/issues/502), [#504](https://github.com/satisfecho/pos/issues/504), [#505](https://github.com/satisfecho/pos/issues/505), [#507](https://github.com/satisfecho/pos/issues/507), [#700](https://github.com/satisfecho/pos/issues/700), [#701](https://github.com/satisfecho/pos/issues/701), [#702](https://github.com/satisfecho/pos/issues/702), [#704](https://github.com/satisfecho/pos/issues/704), [#705](https://github.com/satisfecho/pos/issues/705), [#706](https://github.com/satisfecho/pos/issues/706). Phase 2 epic [#512](https://github.com/satisfecho/pos/issues/512) (#513-#516): [0114-seo-phase2-issues.md](0114-seo-phase2-issues.md).

Webmaster submission runbook (GSC / Bing / IndexNow / Brave): [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md).

Baseline audit (empty SPA shell before prerender): `docs/seo-audit-baseline.md`.

## What we ship

| Asset / behaviour | Location |
|-------------------|----------|
| Default document title, meta description, Open Graph / Twitter tags, canonical | `front/src/index.html` (static shell; overwritten per route when prerendered) |
| JSON-LD `Organization` + `SoftwareApplication` (AGPL, offer, sameAs GitHub) | `front/src/index.html` |
| SEO page registry SSOT (id, path, title, description, H1, indexability, render mode) | `front/src/app/seo/seo-registry.ts` |
| Per-route titles, descriptions, robots meta, canonical, OG updates | `front/src/app/services/seo.service.ts` (from registry + App bootstrap) |
| Build-time prerender for marketing routes; CSR for staff/auth/tenant | `front/src/app/app.routes.server.ts` + prod `ng build` (browser folder only) |
| Share image (1200x630) | `front/public/og-image.png` |
| Crawler rules (Allow aligned with registry; Disallow staff/auth) | `front/public/robots.txt` via `npm run generate:sitemap` (#504) |
| Marketing URL list (indexable registry × en|de|es + xhtml hreflang) | `front/public/sitemap.xml` via `npm run generate:sitemap` (#504/#506) |
| Locale marketing paths + reciprocal hreflang | `/{en|de|es}/…` routes, `SeoService` + nginx/`serve:seo-static` redirects (#506) |
| Agent / LLM listing | `front/public/llms.txt` (also `/.well-known/llms.txt` via nginx) |
| ARD / ai-catalog probes (#565) | nginx + `serve-seo-static`: hard **JSON 404** for `/.well-known/ard.json` and `/.well-known/ai-catalog.json` (never soft HTML via `404.html`) |
| Prod nginx: crawl files as real assets; prerendered HTML; real 404 (+ static `404.html` body, noindex); `/blog` → `/news` 301; CSR `index.csr.html` for app prefixes | `front/nginx.conf`, `front/public/404.html` |
| Local STRICT_404 smoke without prod image | `npm run build -- --configuration production-static` then `npm run serve:seo-static` + `STRICT_404=1 npm run test:seo-prerender` |
| JS-off CI helper (#505) | `npm run test:seo-js-off` (serves dist + STRICT_404 smoke + exhaustive sitemap crawl). GHA: `.github/workflows/seo-js-off.yml` |
| Exhaustive sitemap crawl (#516) | `npm run test:seo-sitemap` (every `<loc>` en\|de\|es). Also run from `test:seo-js-off` |
| Core Web Vitals notes (#516) | [0117-seo-core-web-vitals.md](0117-seo-core-web-vitals.md) - PSI / CrUX procedure + dated snapshot (no ranking claims) |
| Marketing home LCP/CLS (#565, remeasure #599) | 2026-12-06 baseline Performance 56 (LCP 5.9 s, CLS 0.594). Production lab 2026-12-13: Performance 93, LCP 3.1 s, CLS 0. See [0117-seo-core-web-vitals.md](0117-seo-core-web-vitals.md). |

Note: Angular `ng serve` serves `/llms.txt` from `public/` but often **404s** on `/.well-known/*` (dot directories). Production nginx aliases `/.well-known/llms.txt` to the same `llms.txt` file.

English meta copy is intentional for crawlers; guest flows (`/book/:id`, `/delivery/:id`, etc.) still set their own document titles in-component.

Staff and auth shells get `noindex,nofollow` via the SEO service (and matching `Disallow` lines in `robots.txt`). Prod nginx also sends `X-Robots-Tag: noindex, nofollow` on staff and transactional CSR paths (#515) so crawlers see the signal without executing JS.

**robots.txt / noindex are not access control.** They only guide crawlers. Private data stays behind auth and tenant scoping; do not treat crawl rules as a security boundary.

### Indexability rules (#515)

| Surface | Indexable? | How |
|---------|------------|-----|
| Marketing registry with `indexable: true` (`/{en\|de\|es}/…`) | Yes | Prerendered HTML + sitemap |
| `/blog` alias, `/signup` alias | No | Redirect (`/blog` → `/en/news`, `/signup` → `/{lang}/register`) and/or `indexable: false` |
| Staff / auth / portals (`/login`, `/dashboard`, `/provider`, …) | No | SeoService + nginx `X-Robots-Tag` + robots `Disallow` |
| Token / transactional guest (`/reservation?token=…`, `/menu/:token`, `/loyalty/card/…`, payment-success, track) | No | SeoService + nginx `X-Robots-Tag`; still **Allow** in robots so URLs stay fetchable |
| Intentionally published restaurant storefronts (`/public-menu/:id`, `/book/:id`, `/{slug}/book`, `/delivery/:id`, `/waitlist/:id`, `/feedback/:id`, `/careers/:id`, `/loyalty/:id`) | Yes (eligible) | CSR; SeoService `index,follow`; not listed in marketing sitemap |
| Dev (`production: false`) and staging (`staging: true`) builds | No | SeoService forces `noindex,nofollow` on every route |

**Public restaurant storefronts:** only URLs restaurants intentionally publish (tenant id or `public_slug` book/menu/delivery/waitlist/feedback/careers/loyalty join pages) may be indexed. Token-bearing reservation, table-order, loyalty-card, and payment/track URLs must stay noindex.

**Register vs signup:** canonical signup URL is `/{lang}/register`. Bare `/signup` and `/{lang}/signup` **301** to register (nginx + `serve:seo-static` + Angular `redirectTo`). Sitemap lists register only.

**Canonical origin:** `SEO_CANONICAL_ORIGIN` in `seo-registry.ts` (default `https://satisfecho.de`, apex). Canonical / hreflang / OG URLs always use this origin, not the browser hostname (so `www` and apex share the same apex canonicals). Sitemap generation reads the same default (override with env `SEO_CANONICAL_ORIGIN` when regenerating). Prefer apex in GSC; www may keep serving content.

**Trailing slash:** marketing paths normalize without a trailing slash in the registry and canonicals (`/en/features` not `/en/features/`). Locale home may be served as `/en` or `/en/`; redirects and try_files keep both reachable.

### Registry SSOT (#504)

`seo-registry.ts` is the single source for marketing paths. `npm run generate:sitemap` (also `prebuild`) parses `STATIC_MARKETING` from that file plus feature landings and `public/news/index.json`, then writes:

- **`sitemap.xml`** - only `indexable: true` canonicals (excludes `/blog` and `/signup` aliases).
- **`robots.txt`** - `Allow` lines for every registry marketing path (including non-indexable aliases), plus guest prefixes (including transactional URLs that are noindex) and staff `Disallow`.

Do not hand-edit those two public files; change the registry (or guest/Disallow lists in `front/scripts/generate-seo-sitemap.mjs`) and regenerate. Canonical origin is `SEO_CANONICAL_ORIGIN` (`https://satisfecho.de`).

## Verify

After deploy (or locally with the front container / HAProxy):

```bash
# Content-Type must be text/plain or xml - not text/html (SPA fallback)
curl -sI http://127.0.0.1:4202/robots.txt
curl -sI http://127.0.0.1:4202/sitemap.xml
curl -sI http://127.0.0.1:4202/llms.txt
curl -sI http://127.0.0.1:4202/.well-known/llms.txt

curl -s http://127.0.0.1:4202/sitemap.xml | grep -E '/en/pricing|hreflang'
curl -s http://127.0.0.1:4202/llms.txt | head -n 20
curl -sI http://127.0.0.1:4202/ | head -n 5   # expect 302 → /en/ (or de/es by Accept-Language)

# After prod image rebuild (#502/#503/#506): JS-off content + real 404 + locale URLs
curl -s http://127.0.0.1:4202/en/features | grep -o '<h1[^>]*>.*</h1>' | head -1
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:4202/en/this-page-definitely-missing-seo-502
curl -sI http://127.0.0.1:4202/blog | head -n 5   # expect 301 → /en/news
BASE_URL=http://127.0.0.1:4202 STRICT_404=1 npm run test:seo-prerender --prefix front

# Or without rebuilding the Docker front image: production-static dist + local static server
# (from front/): npm run build -- --configuration production-static
# npm run test:seo-js-off
# (equivalent: SEO_STATIC_PORT=8765 npm run serve:seo-static &
#  BASE_URL=http://127.0.0.1:8765 STRICT_404=1 npm run test:seo-prerender)
```

Chrome DevTools → Lighthouse → SEO (or PageSpeed Insights) on `https://satisfecho.de/en` and `/en/features`. Expect meta-description and robots.txt audits to pass. Lighthouse SEO 100 alone is not the accept criteria - initial HTML must carry page content.

Production smoke:

```bash
curl -sI https://satisfecho.de/llms.txt | grep -i content-type
curl -s https://satisfecho.de/sitemap.xml | grep '/en/pricing'
curl -s https://satisfecho.de/en/features | grep -o '<h1[^>]*>.*</h1>' | head -1
curl -s -o /dev/null -w "%{http_code}\n" https://satisfecho.de/en/this-page-definitely-missing-seo-502
BASE_URL=https://satisfecho.de STRICT_404=1 npm run test:seo-prerender --prefix front
```

### Production acceptance gate after deploy (#513)

Post-deploy (and any time against live public URLs only):

```bash
# Both apex + www; discovery assets; JS-off HTML; 404; UA parity; release fingerprints
./scripts/seo-production-acceptance.sh

# After a ship, pin the release (Deploy to amvara9 does this automatically):
EXPECTED_COMMIT=$(git rev-parse --short HEAD) EXPECTED_VERSION=$(node -p "require('./front/package.json').version") \
  ./scripts/seo-production-acceptance.sh
```

Equivalent npm script: `npm run test:seo-production-acceptance --prefix front`.

The gate asserts **live host** health (not tip-of-tree registry copy). Tip assertions (localized H1/meta, signup→register, etc.) stay in `npm run test:seo-js-off` against the built artifact. Optionally nest that smoke on live hosts after those slices ship:

```bash
SEO_RUN_PRERENDER_SMOKE=1 ./scripts/seo-production-acceptance.sh
```

The **Deploy to amvara9** workflow runs this after the basic landing/API smoke so a bad SEO deploy fails the job.

#### Stale title / empty body from external retrieval (findings, 2026-12-05)

Live `https://satisfecho.de/en/` and `https://www.satisfecho.de/en/` return prerendered HTML (`app-root` thousands of chars, page title, H1). HTML responses use `Cache-Control: no-cache, no-store, must-revalidate` (not a long-lived CDN HTML cache). Googlebot UA matches normal UA (no cloaking / bot wall).

Older empty-shell / generic-title reports match the **pre-prerender** baseline in `docs/seo-audit-baseline.md` (CSR `index` only). External tools can still show that stale snapshot when they:

1. Hit a **non-locale** URL that only redirects (`/` → `302` to `/en/`) and stop without following redirects.
2. Use a **cached SERP / third-party crawl** from before the prod image with prerender shipped.
3. Probe a **wrong host or soft-404 path** from the old SPA era.

In-repo fix for deploy regressions is the acceptance gate above; GSC URL Inspection remains the human check for Google's view ([0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md)).

## Category intent (#700, first slice)

Brand search for **Satisfecho POS** already works. Generic category intent (open-source restaurant POS, self-host, QR menu and table ordering, kitchen display) reuses existing marketing routes instead of a second site:

| Intent | Crawlable URL |
|--------|----------------|
| Open-source restaurant POS / AGPLv3 self-host | `/en/features/open-source` (also `/de/…`, `/es/…`) |
| Hosted vs self-host | `/en/pricing` |
| QR menu | `/en/features/qr-menu` |
| QR menu and table ordering | `/en/features/table-ordering` |
| Kitchen display system (KDS) | `/en/features/kitchen-display` |

The homepage and `/features` link to those pages. Copy stays factual: staff can queue cash take-away sales during short outages ([0063-offline-capable-client.md](0063-offline-capable-client.md)); do **not** market Satisfecho as offline-first or offline-only. Comparison pages must not name other products.

This slice does **not** claim ranking success. Directory / Product Hunt / GSC / Bing submissions stay human work (checklist below and [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md)).

## Use-case pages (#701)

Follow-up to #700. Crawlable `/features/:slug` pages for venue types, registered in the SEO registry, prerender, sitemap, homepage, and `/features`:

| Use case | Crawlable URL |
|----------|----------------|
| Cafes | `/en/features/cafe` (also `/de/…`, `/es/…`) |
| Full-service restaurants | `/en/features/restaurant` |
| Food trucks | `/en/features/food-truck` |
| Multi-location groups | `/en/features/multi-location` |

Each page says what it does, who it is for, and how to start (`/register`, demo, or restaurant groups in Settings). Multi-location copy stays on shipped restaurant-group sharing ([0054-restaurant-groups.md](0054-restaurant-groups.md)); it does not claim a single HQ POS for every site. Food-truck copy keeps the same short-outage staff queue rule as #700.

## Buyer-guide pages (#702)

Follow-up to #700 and #701. Crawlable `/features/:slug` decision pages, registered in the SEO registry, prerender, sitemap, homepage, `/features`, and `/pricing`:

| Buyer question | Crawlable URL |
|----------------|----------------|
| When to choose a self-hosted POS | `/en/features/self-hosted-pos` (also `/de/…`, `/es/…`) |
| What to look for in a free restaurant POS | `/en/features/free-restaurant-pos` |
| Offline vs cloud restaurant POS | `/en/features/offline-vs-cloud-pos` |
| AGPLv3 self-hosting considerations | `/en/features/agplv3-self-host` |

Copy stays factual: AGPLv3 self-host with no Satisfecho license fee; hosted QR menu can start free while full POS uses hosted trial/paid plans or self-host; staff cash queue for short outages only ([0063-offline-capable-client.md](0063-offline-capable-client.md)). Pages must not name other products and do not claim ranking success. AGPLv3 notes are product guidance, not legal advice.

## Remaining follow-ups (#502+ / #700 / #701 / #702)

- Locale-specific meta titles / descriptions / H1 / `html lang` / OG+Twitter for en|de|es - Phase 2 #514 (registry `localized` + SeoService).
- Deeper intent landing pages only after reusing existing `/features/:slug` copy. #700 first slice did that for open-source, pricing, QR/table ordering, and KDS.
- Extra UI locales (`ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`) carry translations for the #700-#702 marketing keys (#704, #705). Crawlable marketing URLs remain `/{en|de|es}/…`; other languages apply in place from the language picker.
- GitHub repository description/topics: optional operator edit when the token can change repo metadata.
- Core Web Vitals measurement procedure + dated snapshot - [0117-seo-core-web-vitals.md](0117-seo-core-web-vitals.md) (#516); re-measure after major front deploys.
- IndexNow / Search Console URL inspection - human operators only; full steps in [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md).

## Directory / webmaster checklist (human submits)

Agents do **not** create third-party accounts or buy backlinks. Humans may submit when ready. **GSC / Bing / IndexNow / Brave:** follow [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md) (issue #507).

| Channel | Notes |
|---------|--------|
| Google Search Console | Property for `satisfecho.de`; submit `https://satisfecho.de/sitemap.xml` |
| Bing Webmaster Tools | Same sitemap URL |
| IndexNow | Optional; `npm run indexnow:submit` for changed URLs only; key via `INDEXNOW_KEY` / deploy-host file |
| AlternativeTo | Product: Satisfecho POS / open-source restaurant POS |
| Product Hunt | Launch when messaging is ready |
| OpenAlternative | Open-source alternatives directory |
| SaaSHub | SaaS / POS listing |

Always brand the query and listing name as **Satisfecho POS** (or "open-source restaurant POS"), not bare "Satisfecho".

## GitHub surface

Repo homepage URL should be `https://satisfecho.de`. Topics stay useful (`restaurant-pos`, `point-of-sale`, `self-hosted`, etc.). Assistants can start from [`llms.txt`](https://satisfecho.de/llms.txt) and the GitHub README.
