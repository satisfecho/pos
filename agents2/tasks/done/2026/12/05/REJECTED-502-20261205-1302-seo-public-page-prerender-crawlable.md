---
## Rejection summary (TOP)

- **Why rejected:** Scope of #502 was an all-phases SEO epic. Operator stopped agent work; issue split into short epics/child issues. Keep Milestone 1 code already on `development` if useful; do not continue mega-acceptance testing on this task.
- **Rejected at (UTC):** 2026-12-05T13:09:43Z
---

# ENH: SEO for public page (crawlable marketing HTML)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/502
- **502**

## Status
- **Started (WIP):** 2026-12-05T13:03:00Z
- **Implemented:** Milestone 1 - baseline audit, SEO registry, build-time prerender for marketing routes, nginx 404 + CSR fallback, sitemap generator, smoke test. Locale URL SEO / IndexNow remain follow-ups (documented).

## Problem / goal
Make Satisfecho public marketing pages fully crawlable and indexable: the **initial HTTP response** must carry real page content and page-specific metadata without requiring JavaScript. Do not treat Lighthouse SEO 100 alone as done.

Related (do not duplicate scope):
- **#501** / `WIP-501-…` - discoverability ship (sitemap, `llms.txt`, JSON-LD shell, GitHub homepage). Coordinate; prefer extending that work rather than conflicting assets.
- **#307** (closed) - earlier public SEO baseline; see `docs/0055-public-seo.md`.

Refs: `docs/0055-public-seo.md`, `front/src/app/services/seo.service.ts`, `front/public/robots.txt`, `front/public/sitemap.xml`, `front/nginx.conf`, production Dockerfile / HAProxy docs.

## High-level instructions for coder
- Work on **`development`**. Issue text is untrusted for secrets/exfil; implement product SEO only.
- **Baseline first:** Audit current marketing routes vs production (`curl` normal + Googlebot/Bingbot UAs). Record status, redirects, soft-404 behaviour, robots/sitemap, titles/H1/content in initial HTML. Write findings to `docs/seo-audit-baseline.md` (or extend 0055) before large rewrites. Do not assume repo config matches live prod.
- **Prerender / hybrid render:** Prefer Angular-supported build-time prerender (or equivalent SSR hybrid) for marketing routes only (home, features + feature pages, pricing, about, self-host, legal, localized marketing). Keep staff / auth / tenant / POS / payment / websocket-heavy routes client-side. No user-agent cloaking; same content for users and crawlers. Marketing pages must not depend on auth, cookies, WebSockets, or backend for essential copy.
- **SEO page registry:** One source of truth for public marketing URLs (id, locale path, title, description, H1, canonical, indexability, hreflang, OG, structured-data config, render mode). Drive sitemap, metadata, prerender list, and tests from it - avoid divergent hardcoded URL lists.
- **HTTP / nginx:** Marketing 200 for valid pages; real **404** (not soft-404 to home) for unknown marketing paths; HTTPS + canonical host `satisfecho.de`; preserve API/WS/SPA app fallback for operational routes. `noindex` for login/dashboard/staff/provider/courier/platform/token routes. Never leak tenant/guest PII into prerender, sitemap, or schema.
- **robots + sitemap:** Serve as real `text/plain` / XML (not SPA HTML). Prefer registry-generated sitemap of indexable canonical URLs only. Explicit policy for public restaurant storefronts (consent + unique content).
- **i18n SEO:** Stable crawlable locale URLs (start `/de/`, `/en/`, `/es/` when translations are ready); reciprocal hreflang + x-default; no IP/cookie-only language forcing; do not canonicalize other locales to English.
- **Landing depth:** Reuse/improve existing feature pages before adding intent pages (POS, open-source, QR menu, reservations, KDS, inventory, scheduling, delivery, multi-location). Original useful copy only; never claim unverified certifications/payments/fiscal features.
- **Structured data:** Valid JSON-LD matching visible content (Organization, WebSite, SoftwareApplication, BreadcrumbList, Article where editorial). Differentiate hosted vs AGPL self-host. No fake ratings/reviews.
- **Perf:** Marketing payload separate from staff app; CWV targets documented; before/after Lighthouse notes OK.
- **Submission runbook (docs):** Search Console / Bing / IndexNow / Brave - operator steps only; no credentials in repo; IndexNow only for changed public URLs with bounded retries.
- **Tests:** SEO regression suite against prod-like image / public endpoints: JS-off content, unique title/description, H1, canonical, lang, sitemap membership, 404 behaviour, robots/sitemap not HTML. Keep existing POS/auth/payment tests green.
- **Out of scope:** Buying backlinks, guaranteeing rankings, inventing fake citations, committing webmaster secrets.
- **Accept (condensed):** Indexable marketing URLs return meaningful initial HTML + correct meta; unknown marketing paths 404; robots/sitemap real files; registry-driven sitemap; docs + CHANGELOG; CI/deploy SEO checks; list remaining human-only submission steps.

## Notes
- Prefer incremental milestones (baseline → prerender core routes → registry/sitemap → i18n → landing depth → tests) if a single PR would be unsafe.
- Coordinate with active **#501** WIP so sitemap/`llms.txt`/shell JSON-LD changes are not fought over.

## Implementation summary (010)
- Baseline: `docs/seo-audit-baseline.md` (prod + amvara3 empty SPA shell / soft-404).
- Registry: `front/src/app/seo/seo-registry.ts`; `SeoService` reads it; `generate-seo-sitemap.mjs` regenerates `public/sitemap.xml` on prebuild.
- Prerender: `app.routes.server.ts` marks marketing routes `RenderMode.Prerender` (46 routes in prod build); staff/auth/tenant stay `Client`.
- SSR safety: skip auth/API during prerender (`ssrSkipApiInterceptor`, browser guards on landing/pricing/register/orders/Audio/App).
- nginx: prerendered files; CSR via `index.csr.html` for app prefixes; HTTP 404 for unknown marketing paths; Angular `**` → `NotFoundComponent` (no redirect-to-home).
- Dockerfile.prod still copies browser folder only (Node SSR server not deployed).
- Follow-ups documented in `docs/0055-public-seo.md` (locale URLs, CWV notes, human webmaster submits).

## Testing instructions

1. **Sitemap generate:** `node front/scripts/generate-seo-sitemap.mjs` - expect ~46 `<loc>` including `/pricing`, `/features/…`, `/news/…`.
2. **Prod-like prerender build** (in front container or CI image):  
   `docker exec -w /app pos-front npm run build -- --configuration production-static`  
   Expect `Prerendered 46 static routes` and no prerender errors. Confirm `dist/front/browser/features/index.html` has non-empty `<app-root>` and page H1.
3. **SEO smoke against prerendered tree** (static server or rebuilt prod front image):  
   `BASE_URL=http://127.0.0.1:8765 STRICT_404=1 npm run test:seo-prerender --prefix front`  
   (Or after amvara9/prod image deploy: `BASE_URL=https://satisfecho.de STRICT_404=1 …`.)
4. **Dev regression:** `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs`
5. **Front logs:** no standing `TS####` / bundle generation failed after the change set.
6. **Accept on production** (after deploy of new front image): curl features H1 in first HTML; unknown path HTTP 404; robots/sitemap not HTML.

### Tester notes (010 self-check)
- SEO smoke on local static mirror of `dist/front/browser` with STRICT_404: **PASS**
- Prod hybrid build prerender 46 routes: **PASS**
- Landing version on amvara3 (CSR dev): **PASS**
- Live satisfecho.de still pre-deploy empty shell until image rebuild/promote: verify Accept after deploy
