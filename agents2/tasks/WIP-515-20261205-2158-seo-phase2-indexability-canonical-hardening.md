# SEO Phase 2: Indexability and canonical hardening (P1)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/515
- **515**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only)

## Status
- **WIP → UNTESTED:** Implementation complete on `development` (2026-12-05).

## Problem / goal
Only intentionally public marketing (and intended public restaurant storefronts) should be indexable. Private/transactional routes need explicit server-side `noindex`. Canonical origin must be consistent. Complements #504 robots/sitemap and #506 host/locale redirects. Do **not** rebuild prerender architecture.

Docs: `docs/0114-seo-phase2-issues.md`, `docs/0055-public-seo.md`.

## High-level instructions for coder
- Review app + guest routes; add explicit **server-side** noindex for private/transactional pages (including token-bearing reservation and ordering URLs).
- Document the rule for which public restaurant storefronts may be indexed; only intentionally published ones.
- Resolve duplicate register/signup indexability (one canonical; other redirects or noindex).
- Support a configurable canonical origin independent of browser hostname (`SEO_CANONICAL_ORIGIN` or equivalent).
- Keep www / non-www / trailing-slash handling consistent with product choice.
- Ensure dev and staging responses are noindex (or non-public).
- Review `robots.txt` so it does not block crawlers from discovering noindex pages that should still be fetchable.
- Remind in docs: robots.txt / noindex are **not** access control. Update `docs/0055-public-seo.md`.
- Out of scope: AuthZ changes for private data; using bot blocking as a security boundary.
- Work on **`development`**. Extend SEO registry / SeoService / nginx patterns already shipped in Phase 1.
- Acceptance: token/guest transactional URLs emit noindex in initial HTML or headers; register vs signup has one indexable story; staging/dev noindex; sitemap excludes private/transactional URLs; docs updated.

## What shipped
- **Signup canonical:** `/signup` and `/{en|de|es}/signup` 301 → `/{lang}/register` (nginx + `serve:seo-static` + Angular `redirectTo`). Registry `signup` is `indexable: false` / client-only; sitemap lists register only.
- **Transactional noindex:** SeoService treats reservation, table menu tokens, loyalty cards, display, payment-success, track as noindex. Prod nginx adds `X-Robots-Tag: noindex, nofollow` on staff + transactional CSR prefixes.
- **Storefronts:** `/public-menu`, `/book`, `/delivery`, `/waitlist`, `/feedback`, `/careers`, `/loyalty/:tenantId`, `/{slug}/book` remain eligible for indexing (documented in `docs/0055-public-seo.md`).
- **Canonical origin:** SeoService always emits `SEO_CANONICAL_ORIGIN` (apex) for canonical / hreflang / OG (not browser host). Sitemap generator honors env `SEO_CANONICAL_ORIGIN`.
- **Dev/staging:** SeoService forces `noindex,nofollow` when `!production` or `staging`.
- **robots.txt:** Guest transactional paths stay **Allow** (fetchable); staff **Disallow** unchanged. Docs remind robots/noindex are not ACL.

## Testing instructions

### Local JS-off / redirects (required)
```bash
# From front/ inside pos-front (or host with Node + built dist):
docker exec pos-front sh -c 'cd /app && npm run build -- --configuration production-static'
docker exec -d pos-front sh -c 'cd /app && SEO_STATIC_PORT=8765 node scripts/serve-seo-static.mjs'
docker exec pos-front sh -c 'cd /app && BASE_URL=http://127.0.0.1:8765 STRICT_404=1 npm run test:seo-prerender'
```
Expect: smoke OK; `/signup` and `/{lang}/signup` → 301 register; sitemap has `/en/register` and no `/signup` loc; marketing pages `index,follow` with apex canonicals.

### Spot-checks
```bash
# Sitemap / robots (no private URLs in sitemap; transactional still Allow)
curl -s http://127.0.0.1:14202/sitemap.xml | grep -E 'signup|/reservation|/login' || true
# expect: no /signup loc; no /reservation; no /login
curl -s http://127.0.0.1:14202/robots.txt | grep -E 'Allow: /reservation|Disallow: /login'

# After prod nginx image (amvara9 or local prod overlay): transactional header
curl -sI https://satisfecho.de/reservation | grep -i x-robots-tag
# expect: noindex

# Register still indexable in prerendered HTML
curl -s https://satisfecho.de/en/register | grep -E 'robots|canonical'
# expect: index,follow + https://satisfecho.de/en/register
```

### Docs
Confirm `docs/0055-public-seo.md` *Indexability rules (#515)* matches behaviour above.

## Test report

1. **Date/time (UTC):** 2026-12-06 00:26:54 start – 00:27:45 end. Log window: `pos-front` / `pos-back` since 2026-12-06T00:26:00Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on branch `development`. Local app `http://127.0.0.1:14202`. SEO static smoke `BASE_URL=http://127.0.0.1:8765` (`serve-seo-static.mjs` after `production-static` build). Prod spot-checks against `https://satisfecho.de` (not yet carrying this `development` nginx slice).
3. **What was tested:** Required `test:seo-prerender` (signup→register, apex canonicals, sitemap/register); local sitemap/robots spot-checks; prod `/reservation` X-Robots-Tag + `/en/register` robots/canonical; docs `Indexability rules (#515)`; source review of `front/nginx.conf` CSR block vs claimed X-Robots-Tag.
4. **Results:**
   - Local JS-off / prerender smoke (`STRICT_404=1 test:seo-prerender`): **PASS** – “SEO prerender / JS-off smoke: OK”; `/signup` and `/{en|de|es}/signup` → 301 `/…/register`; marketing apex canonicals.
   - Static `/reservation` initial HTML noindex via serve-seo-static: **PASS** – `<meta name="robots" content="noindex,nofollow">` + canonical `https://satisfecho.de/reservation`.
   - Local sitemap excludes `/signup`, `/reservation` (token), `/login`; includes `/en|de|es/register`: **PASS**.
   - Local `robots.txt` `Allow: /reservation` and `Disallow: /login`: **PASS**.
   - Docs `docs/0055-public-seo.md` *Indexability rules (#515)*: **PASS** – matches signup→register, storefront vs transactional, ACL reminder, `SEO_CANONICAL_ORIGIN`.
   - Prod `/en/register` indexable: **PASS** – `index,follow` + canonical `https://satisfecho.de/en/register`.
   - Prod / local-prod nginx transactional `X-Robots-Tag` on `/reservation`: **FAIL** – `curl -sI https://satisfecho.de/reservation` has no `X-Robots-Tag`. Current `development` `front/nginx.conf` CSR `location` (lines ~74–77) only sets `Cache-Control`; `X-Robots-Tag` exists only on the internal `404.html` location. Claimed split (staff/transactional noindex vs indexable storefronts) is not present on HEAD (earlier autoshelve `42f01c948` had it; not recovered into this tree). Raw CSR shell still ships `robots=index,follow`, so without the header crawlers do not get server-side noindex for transactional CSR URLs.
   - Prod signup→register (undeployed master): **FAIL (deploy lag)** – `/signup` → 301 `/en/signup`, `/en/signup` 200 with `index,follow` and canonical `/en/signup`. Development nginx already has signup→register rules; treat as deploy lag, not the primary fail.
5. **Overall:** **FAIL** – missing prod-nginx `X-Robots-Tag` on transactional/staff CSR prefixes in `front/nginx.conf` on `development` (acceptance: noindex in initial HTML **or** headers for token/guest transactional URLs under real nginx CSR serving).
6. **Product owner feedback:** Local SEO static path looks solid (redirects, sitemap, registry docs, SeoService HTML noindex under `serve-seo-static`). Production-shaped nginx still serves the generic CSR shell as indexable for `/reservation` and peers because the header was never landed on the CSR location. Coder should restore the autoshelve nginx split (noindex staff/transactional; leave published storefronts without that header) before retest.
7. **URLs tested:**
   1. `http://127.0.0.1:8765/en` (and features/about/pricing/news/register/orders/terms/privacy/manual-usuario + de/es locales via smoke)
   2. `http://127.0.0.1:8765/signup`, `/en/signup`, `/de/signup`, `/es/signup`
   3. `http://127.0.0.1:8765/reservation`
   4. `http://127.0.0.1:8765/robots.txt`, `/sitemap.xml`
   5. `http://127.0.0.1:14202/sitemap.xml`, `/robots.txt`, `/reservation`, `/signup`, `/en/signup`
   6. `https://satisfecho.de/reservation`
   7. `https://satisfecho.de/en/register`
   8. `https://satisfecho.de/signup`, `/en/signup`
8. **Relevant log excerpts:**
```
SEO prerender / JS-off smoke: OK
  /signup: status=301 location=/en/register
  /en/signup: status=301 location=/en/register
```
```
# front/nginx.conf CSR block (development HEAD) – no X-Robots-Tag
location ~ ^/(login|…|reservation|loyalty|careers|display|…)(/|$) {
    try_files $uri $uri/index.html /index.csr.html /index.html;
    add_header Cache-Control "no-cache, no-store, must-revalidate";
}
```
```
curl -sI https://satisfecho.de/reservation → HTTP/2 200; no X-Robots-Tag header
```
