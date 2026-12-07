---
## Closing summary (TOP)

- **What happened:** SEO Phase 2 indexability/canonical hardening (#515) was implemented, retested after a prior nginx `X-Robots-Tag` FAIL, and verified PASS.
- **What was done:** Server-side noindex for staff/token CSR paths, signup→register 301, apex `SEO_CANONICAL_ORIGIN`, storefront index eligibility, and docs in `docs/0055-public-seo.md`; CSR location split restored in `front/nginx.conf`.
- **What was tested:** Alpine nginx header split, signup 301s, `test:seo-prerender`, sitemap/robots, and docs - overall PASS (amvara9 header deferred until promote).
- **Why closed:** All local/prod-conf acceptance criteria passed after the retest fix.
- **Closed at (UTC):** 2026-12-06 00:37
---

# SEO Phase 2: Indexability and canonical hardening (P1)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/515
- **515**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only)

## Status
- **WIP → UNTESTED:** Retest after nginx `X-Robots-Tag` CSR split restored (2026-12-06). Prior FAIL was missing header on staff/transactional CSR locations.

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

## Fix after tester FAIL (2026-12-06)
Restored the CSR location split in `front/nginx.conf` (lost when autoshelve recovery only landed signup redirects):

1. **Staff / auth / token CSR** (`/login`, `/reservation`, `/menu`, `/display`, portals, …): `X-Robots-Tag: noindex, nofollow`.
2. **`/loyalty/card/…`**: same noindex header (join `/loyalty/:id` stays indexable).
3. **`/delivery/:id/(payment-success|track)`**: same noindex header (storefront `/delivery/:id` stays indexable).
4. **Published storefronts** (`/book`, `/delivery`, `/waitlist`, `/feedback`, `/public-menu`, `/loyalty`, `/careers`): CSR without `X-Robots-Tag`.

Local nginx alpine smoke (stub upstreams): `/reservation`, `/login`, `/menu/tok`, `/loyalty/card/tok`, `/delivery/1/track` → header present; `/book/1`, `/delivery/1`, `/loyalty/1` → header absent; `/signup` → 301 `/en/register`.

## Testing instructions

### Nginx header split (required - prior FAIL)
Inspect `front/nginx.conf` and/or run against a prod-shaped nginx (prod image, or alpine with this conf + stub `pos-back`/`pos-ws-bridge` hosts):

```bash
# Expect X-Robots-Tag: noindex, nofollow
curl -sI http://127.0.0.1:<nginx>/reservation | grep -i x-robots-tag
curl -sI http://127.0.0.1:<nginx>/login | grep -i x-robots-tag
curl -sI http://127.0.0.1:<nginx>/menu/tok | grep -i x-robots-tag
curl -sI http://127.0.0.1:<nginx>/loyalty/card/tok | grep -i x-robots-tag
curl -sI http://127.0.0.1:<nginx>/delivery/1/track | grep -i x-robots-tag

# Expect NO X-Robots-Tag (storefronts eligible for index)
curl -sI http://127.0.0.1:<nginx>/book/1 | grep -i x-robots-tag || echo 'OK no header'
curl -sI http://127.0.0.1:<nginx>/delivery/1 | grep -i x-robots-tag || echo 'OK no header'
curl -sI http://127.0.0.1:<nginx>/loyalty/1 | grep -i x-robots-tag || echo 'OK no header'
```

After amvara9 promote of this `development` slice:
```bash
curl -sI https://satisfecho.de/reservation | grep -i x-robots-tag
# expect: noindex
```

### Local JS-off / redirects (regression)
```bash
docker exec pos-front sh -c 'cd /app && npm run build -- --configuration production-static'
docker exec -d pos-front sh -c 'cd /app && SEO_STATIC_PORT=8765 node scripts/serve-seo-static.mjs'
docker exec pos-front sh -c 'cd /app && BASE_URL=http://127.0.0.1:8765 STRICT_404=1 npm run test:seo-prerender'
```
Expect: smoke OK; `/signup` and `/{lang}/signup` → 301 register; sitemap has `/en/register` and no `/signup` loc; marketing pages `index,follow` with apex canonicals.

### Spot-checks
```bash
curl -s http://127.0.0.1:14202/sitemap.xml | grep -E 'signup|/reservation|/login' || true
# expect: no /signup loc; no /reservation; no /login
curl -s http://127.0.0.1:14202/robots.txt | grep -E 'Allow: /reservation|Disallow: /login'
```

### Docs
Confirm `docs/0055-public-seo.md` *Indexability rules (#515)* matches behaviour above.

### Pass/fail criteria
- **PASS** if staff/transactional CSR responses include `X-Robots-Tag: noindex, nofollow`, published storefront CSR does not, signup→register still 301, and prior prerender/sitemap/robots checks still pass.
- **FAIL** if `/reservation` (or peers) lack the header under prod nginx, or storefronts incorrectly get noindex via that header.

## Test report

1. **Date/time (UTC):** 2026-12-06 00:36:27Z start - 00:37:16Z end. Log window ~00:36-00:37 UTC.
2. **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (HAProxy `127.0.0.1:14202`); prod-shaped nginx alpine smoke on `127.0.0.1:18080` mounting `front/nginx.conf` (listen patched to 18080) + stub HTML; SEO static server `SEO_STATIC_PORT=8765` inside `pos-front`.
3. **What was tested:** nginx CSR `X-Robots-Tag` staff/transactional vs storefront split; signup 301s; `test:seo-prerender` after `production-static` build; sitemap/robots on 14202; docs Indexability rules (#515). Informational probe of `https://satisfecho.de/reservation` (not yet promoted).
4. **Results:**
   - Staff/tx CSR `X-Robots-Tag: noindex, nofollow` on `/reservation`, `/login`, `/menu/tok`, `/loyalty/card/tok`, `/delivery/1/track`, `/delivery/1/payment-success` via alpine nginx:18080 - **PASS**
   - Storefront CSR no `X-Robots-Tag` on `/book/1`, `/delivery/1`, `/loyalty/1`, `/waitlist/1`, `/public-menu/1` - **PASS**
   - Signup 301: `/signup`→`/en/register`, `/{en|de|es}/signup`→`/{lang}/register` (nginx:18080 + serve-seo-static) - **PASS**
   - `npm run test:seo-prerender` STRICT_404 against :8765 - smoke OK; apex canonicals; marketing `index,follow` - **PASS**
   - Static sitemap has `/en|/de|/es/register`, no bare `/signup` / `/login` / `/reservation` locs - **PASS**
   - Dev `robots.txt` has `Allow: /reservation` and `Disallow: /login` - **PASS**
   - `docs/0055-public-seo.md` Indexability rules (#515) matches shipped behaviour - **PASS**
   - amvara9 `https://satisfecho.de/reservation` HTTP/2 200, **no** `X-Robots-Tag` yet (development slice not promoted; expected until night promote / master deploy) - **N/A / deferred**, not a local FAIL
5. **Overall:** **PASS** (local/prod-conf criteria met; production header lands after promote).
6. **Product owner feedback:** Prior FAIL is fixed: staff and token CSR paths again send server-side noindex while published storefronts stay without that header. Signup stays a 301 alias of register with sitemap listing register only. Ship to amvara9 when the development→master promote runs so production matches this conf.
7. **URLs tested:**
   1. http://127.0.0.1:18080/reservation
   2. http://127.0.0.1:18080/login
   3. http://127.0.0.1:18080/menu/tok
   4. http://127.0.0.1:18080/loyalty/card/tok
   5. http://127.0.0.1:18080/delivery/1/track
   6. http://127.0.0.1:18080/delivery/1/payment-success
   7. http://127.0.0.1:18080/book/1
   8. http://127.0.0.1:18080/delivery/1
   9. http://127.0.0.1:18080/loyalty/1
   10. http://127.0.0.1:18080/waitlist/1
   11. http://127.0.0.1:18080/public-menu/1
   12. http://127.0.0.1:18080/signup (and /en|/de|/es/signup)
   13. http://127.0.0.1:8765/en (and SEO prerender suite paths)
   14. http://127.0.0.1:14202/sitemap.xml
   15. http://127.0.0.1:14202/robots.txt
   16. https://satisfecho.de/reservation (informational)
8. **Relevant log excerpts:**
```
# alpine nginx:18080
X-Robots-Tag: noindex, nofollow   # /reservation /login /menu/tok /loyalty/card/tok /delivery/1/track
OK no header                      # /book/1 /delivery/1 /loyalty/1
Location: /en/register            # /signup 301
SEO prerender / JS-off smoke: OK
<meta name="robots" content="index,follow">  # /en and /en/register
<link rel="canonical" href="https://satisfecho.de/en/register">
# satisfecho.de (pre-promote): HTTP/2 200, no X-Robots-Tag
```
