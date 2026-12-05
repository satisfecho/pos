# Public SEO and discoverability (satisfecho.de)

Short note for marketing / public surfaces of the Angular SPA (`front/`). Brand search tip: prefer **"Satisfecho POS"** / **"open-source restaurant POS"** (Spanish "satisfecho" is a common word and unrelated).

Related issues: [#307](https://github.com/satisfecho/pos/issues/307), [#501](https://github.com/satisfecho/pos/issues/501), [#502](https://github.com/satisfecho/pos/issues/502), [#504](https://github.com/satisfecho/pos/issues/504), [#505](https://github.com/satisfecho/pos/issues/505), [#507](https://github.com/satisfecho/pos/issues/507). Phase 2 epic [#512](https://github.com/satisfecho/pos/issues/512) (#513–#516): [0114-seo-phase2-issues.md](0114-seo-phase2-issues.md).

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
| Prod nginx: crawl files as real assets; prerendered HTML; real 404 (+ static `404.html` body, noindex); `/blog` → `/news` 301; CSR `index.csr.html` for app prefixes | `front/nginx.conf`, `front/public/404.html` |
| Local STRICT_404 smoke without prod image | `npm run build -- --configuration production-static` then `npm run serve:seo-static` + `STRICT_404=1 npm run test:seo-prerender` |
| JS-off CI helper (#505) | `npm run test:seo-js-off` (serves dist + STRICT_404 smoke). GHA: `.github/workflows/seo-js-off.yml` |

Note: Angular `ng serve` serves `/llms.txt` from `public/` but often **404s** on `/.well-known/*` (dot directories). Production nginx aliases `/.well-known/llms.txt` to the same `llms.txt` file.

English meta copy is intentional for crawlers; guest flows (`/book/:id`, `/delivery/:id`, etc.) still set their own document titles in-component.

Staff and auth shells get `noindex,nofollow` via the SEO service (and matching `Disallow` lines in `robots.txt`).

### Registry SSOT (#504)

`seo-registry.ts` is the single source for marketing paths. `npm run generate:sitemap` (also `prebuild`) parses `STATIC_MARKETING` from that file plus feature landings and `public/news/index.json`, then writes:

- **`sitemap.xml`** - only `indexable: true` canonicals (excludes `/blog` alias).
- **`robots.txt`** - `Allow` lines for every registry marketing path (including non-indexable `/blog`), plus guest prefixes and staff `Disallow`.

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

## Remaining follow-ups (#502+)

- Locale-specific meta titles (registry copy is still English; body follows URL locale via i18n).
- Deeper intent landing pages only after reusing existing `/features/:slug` copy.
- Core Web Vitals before/after notes on prod after deploy.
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
