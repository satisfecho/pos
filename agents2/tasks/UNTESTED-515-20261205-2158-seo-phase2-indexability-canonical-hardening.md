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
