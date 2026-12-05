---
## Closing summary (TOP)

- **What happened:** Issue #504 made `seo-registry.ts` the SSOT for sitemap and robots marketing paths under epic #502.
- **What was done:** Generator parses `STATIC_MARKETING`; regenerated sitemap/robots; docs Registry SSOT section; smoke content-type checks tightened.
- **What was tested:** Registry match, curl Content-Types on `:14202`, smoke robots/sitemap ctypes, landing regression, docs - overall **PASS**.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-05 13:54
---

# SEO: page registry SSOT + generated sitemap/robots

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/504
- **504**
- **Epic:** #502

## Status
- **Started (WIP):** 2026-12-05T13:51:56Z
- **Implemented:** 2026-12-05T13:54:00Z - registry-driven sitemap + robots Allow; docs + smoke content-type checks

## Problem / goal
See GitHub #504. Short slice under epic #502. Do not expand into full #502 phases.

## High-level instructions for coder
- Work on development branch; sync before edits (./scripts/git-sync-development.sh).
- Implement only #504 acceptance criteria.
- Coordinate with #501 / other SEO FEATs; no Redmine/customer names in public copy.
- Prefer extending existing Milestone 1 SEO/prerender work over rewrites.

## Acceptance Criteria
- [x] Regenerating sitemap matches registry (generator parses `STATIC_MARKETING`; no hardcoded marketing URL list)
- [x] `curl -sI` robots = text/plain, sitemap = xml (verified on amvara3 `:14202`)
- [x] Docs in `docs/0055-public-seo.md` (Registry SSOT section + table)

## Implementation summary (010)
- **`front/scripts/generate-seo-sitemap.mjs`:** Parses `seo-registry.ts` `STATIC_MARKETING` as SSOT; writes indexable-only `sitemap.xml`; regenerates `robots.txt` Allow lines from all registry marketing paths (+ guest Allows / staff Disallows).
- Regenerated `front/public/sitemap.xml` and `front/public/robots.txt` (adds `Allow: /manual-usuario`; keeps `/blog` out of sitemap).
- Smoke: stricter content-type checks in `test-seo-prerender.mjs`.
- Docs / CHANGELOG Unreleased note for #504.

## Notes
- Labels: enhancement, agent:wip
- Do not expand into #505 CI suite, #506 locale/hreflang, #507 webmaster runbook.

## Testing instructions

1. **Regenerate matches registry:**
   ```bash
   cd front && node scripts/generate-seo-sitemap.mjs
   # Expect: N static indexable + features + news; robots Allow aligned with registry paths
   # /blog must NOT appear as a <loc> in sitemap.xml; Allow: /blog and Allow: /manual-usuario in robots.txt
   ```

2. **Content-Type (dev HAProxy / amvara3):**
   ```bash
   curl -sI http://127.0.0.1:14202/robots.txt | grep -i content-type   # text/plain
   curl -sI http://127.0.0.1:14202/sitemap.xml | grep -i content-type  # xml
   curl -s http://127.0.0.1:14202/sitemap.xml | grep -E 'pricing|/news|manual-usuario'
   ```

3. **Smoke content-types (same BASE_URL):**
   ```bash
   BASE_URL=http://127.0.0.1:14202 node front/scripts/test-seo-prerender.mjs
   # On ng serve, H1/app-root failures are expected (CSR shell). Accept for #504 if robots/sitemap ctype lines are OK.
   # For full prerender H1: STRICT_404=1 with serve:seo-static (see #503).
   ```

4. **Landing regression:**
   ```bash
   BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs
   ```

### Tester notes (010 self-check)
- Registry match assert: **PASS** (all STATIC_MARKETING paths)
- curl content-types on `:14202`: **PASS** (text/plain, text/xml)
- Landing version: **PASS** (2.3.8)
- Docs `0055-public-seo.md` Registry SSOT section present

## Test report

1. **Date/time (UTC):** 2026-12-05T13:53:30Z start; finished ~2026-12-05T13:54:10Z. Log window: `docker logs --since 15m` pos-front / pos-haproxy.
2. **Environment:** `docker compose` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml` (HAProxy `127.0.0.1:14202`). Branch: `development`. `BASE_URL=http://127.0.0.1:14202`.
3. **What was tested:** Registry SSOT regenerate (`generate-seo-sitemap.mjs` parses `STATIC_MARKETING`); sitemap excludes `/blog`; robots Allows include `/blog` and `/manual-usuario`; Content-Type for robots/sitemap via curl + smoke; docs Registry SSOT; landing version regression.
4. **Results:**
   - Regenerating sitemap matches registry (generator parses STATIC_MARKETING; no hardcoded marketing URL list): **PASS** - wrote 46 URLs (11 static indexable, 33 features, 2 news); robots Allow aligned with 12 registry marketing paths; node assert all 12 STATIC_MARKETING rows vs sitemap/robots **PASS**.
   - `/blog` not in sitemap `<loc>`; `Allow: /blog` and `Allow: /manual-usuario` in robots: **PASS**
   - `curl -sI` robots = text/plain, sitemap = xml: **PASS** (`content-type: text/plain`, `content-type: text/xml` on `:14202`)
   - sitemap body includes pricing / news / manual-usuario: **PASS**
   - Smoke content-types (robots/sitemap ctype OK; H1/app-root CSR fails accepted per instructions): **PASS** for #504 scope (`/robots.txt ctype=text/plain`, `/sitemap.xml ctype=text/xml`; script overall FAILED on CSR H1 as expected on ng serve)
   - Landing regression: **PASS** - version `2.3.8 889bb6e78`, demo restaurant card OK
   - Docs `docs/0055-public-seo.md` Registry SSOT (#504) section: **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** Sitemap and robots are correctly driven from `seo-registry.ts`, so marketing path changes only need a registry edit plus regenerate. Served Content-Types on amvara3 HAProxy are correct for crawlers. Note: `front/public/robots.txt` / `sitemap.xml` may still be dirty vs last commit until the committer lands them; regenerate output is consistent with the registry.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/robots.txt
   3. http://127.0.0.1:14202/sitemap.xml
   4. (smoke also hit) http://127.0.0.1:14202/features, /pricing, /about, /news, /terms, /blog, /this-page-definitely-missing-seo-502
8. **Relevant log excerpts:**
   - Generator: `generate-seo-sitemap: wrote 46 URLs to public/sitemap.xml (11 static indexable, 33 features, 2 news); robots Allow aligned with 12 registry marketing paths`
   - curl: `content-type: text/plain` (robots); `content-type: text/xml` (sitemap)
   - smoke: `/robots.txt: status=200 ctype=text/plain`; `/sitemap.xml: status=200 ctype=text/xml`
   - landing: `Version element text: 2.3.8 889bb6e78 …` / `RESULT: Landing page shows version and demo restaurant card.`
   - pos-front after regen: `Application bundle generation complete. [0.098 seconds] - 2026-12-05T13:53:37.003Z` (earlier transient missing `marketing-link.pipe` resolve errors recovered; landing still 200)
