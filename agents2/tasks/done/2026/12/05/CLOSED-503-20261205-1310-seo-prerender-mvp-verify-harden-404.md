---
## Closing summary (TOP)

- **What happened:** Issue #503 asked to verify/harden marketing prerender MVP so crawlers get H1/body without JS and unknown paths return a real HTTP 404.
- **What was done:** Confirmed prerender HTML for core routes; hardened nginx `error_page` + static `404.html`; `/blog` 301 to `/news`; expanded STRICT_404 smoke and `serve:seo-static`; updated SEO docs.
- **What was tested:** STRICT_404 smoke on production-static dist PASS (H1/body, 404 body, blog redirect); amvara3 landing version PASS; prod STRICT_404 deferred until front image promote.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-05 13:35
---

# SEO: verify/harden marketing prerender MVP + real 404

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/503
- **503**
- **Epic:** #502

## Status
- **Started (WIP):** 2026-12-05T13:33:41Z
- **Implemented:** 2026-12-05T13:40:00Z - verified Milestone 1 prerender; hardened nginx 404 body + `/blog` 301; expanded smoke + `serve:seo-static`

## Problem / goal
See GitHub #503. Short slice under epic #502. Do not expand into full #502 phases.

## High-level instructions for coder
- Work on development branch; sync before edits (./scripts/git-sync-development.sh).
- Implement only #503 acceptance criteria.
- Coordinate with #501 / other SEO FEATs; no Redmine/customer names in public copy.
- Prefer extending existing Milestone 1 SEO/prerender work over rewrites.

## Acceptance Criteria
- [x] Curl (no JS) shows H1/body on core routes (verified against production-static dist)
- [x] Unknown path returns HTTP 404 with static `404.html` body (noindex)
- [x] Docs note in `docs/0055-public-seo.md` (+ baseline note)
- [x] Smoke script / documented BASE_URL check (`STRICT_404=1`, `serve:seo-static`)

## Implementation summary (010)
- Confirmed existing prerender HTML for `/`, `/features`, `/pricing`, `/about`, `/news`, `/terms` (non-empty `app-root`, page title, H1, meta description).
- **nginx:** `error_page 404 /404.html` (internal, noindex header); `/blog` and `/blog/` → 301 `/news`; documented that pure marketing prefixes stay on `location /` (no CSR soft-fallback).
- **Assets:** `front/public/404.html` static not-found page.
- **Smoke:** expanded `test-seo-prerender.mjs` (news, terms, meta description, 404 body, blog redirect under STRICT_404).
- **Local prod-like:** `front/scripts/serve-seo-static.mjs` + `npm run serve:seo-static`.
- Docs: `docs/0055-public-seo.md`, `docs/seo-audit-baseline.md`; CHANGELOG Unreleased.
- Live `satisfecho.de` still empty shell until prod front image rebuild/promote (out of this FEAT's deploy scope).

## Notes
- Labels: enhancement, agent:wip
- Do not expand into #504 registry SSOT, #505 CI suite, #507 webmaster runbook.

## Testing instructions

1. **Prerendered tree smoke (STRICT_404):**
   ```bash
   # If dist is stale, rebuild inside front container:
   # docker exec -w /app pos-front npm run build -- --configuration production-static
   SEO_STATIC_PORT=8765 npm run serve:seo-static --prefix front &
   BASE_URL=http://127.0.0.1:8765 STRICT_404=1 npm run test:seo-prerender --prefix front
   ```
   Expect OK: core routes with H1/body; missing path HTTP 404 + "Page not found"; `/blog` 301 → `/news`.

2. **Dev landing regression (amvara3):**
   ```bash
   BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs
   ```

3. **After prod image deploy:**  
   `BASE_URL=https://satisfecho.de STRICT_404=1 npm run test:seo-prerender --prefix front`

### Tester notes (010 self-check)
- STRICT_404 smoke on `serve:seo-static` (existing production-static dist): **PASS**
- Landing version on amvara3: **PASS** (2.3.7)

## Test report

1. **Date/time (UTC):** 2026-12-05T13:34:41Z start; 2026-12-05T13:35:14Z end. Log window: ~13:20-13:35 UTC.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). Branch `development`. SEO static: `SEO_STATIC_PORT=8765` via `npm run serve:seo-static` inside `pos-front`. Landing: `BASE_URL=http://127.0.0.1:14202`. Prod STRICT_404 deferred (no prod image rebuild for this FEAT yet; documented out of scope).
3. **What was tested:** STRICT_404 prerender smoke (H1/body on core routes, real 404 body, `/blog` 301); amvara3 landing version regression; docs presence for #503 notes; informational prod probe only.
4. **Results:**
   - Prerendered core routes (`/`, `/features`, `/pricing`, `/about`, `/news`, `/terms`) return 200 with non-empty H1/app-root: **PASS** - `npm run test:seo-prerender` STRICT_404 OK (e.g. `/features` h1="Everything Satisfecho offers").
   - Unknown path HTTP 404 + "Page not found": **PASS** - `/this-page-definitely-missing-seo-502` status=404 h1="Page not found".
   - `/blog` 301 → `/news`: **PASS** - smoke reported `status=301 location=/news`.
   - Docs note (`docs/0055-public-seo.md`, `docs/seo-audit-baseline.md`): **PASS** - STRICT_404 / `serve:seo-static` / nginx 404 + `/blog` 301 documented.
   - Landing regression amvara3: **PASS** - version `2.3.7 e94349cae`, demo restaurant card OK.
   - Prod `satisfecho.de` STRICT_404: **N/A (deferred)** - FEAT notes live shell until prod image promote; probe still soft-200 empty `app-root` (matches baseline). Not a fail for this slice.
5. **Overall:** **PASS**
6. **Product owner feedback:** Local production-static path now gives crawlers real H1/body and a true 404 page, which is the right Milestone 1 bar before promoting the front image. Once amvara9 rebuilds from this nginx/`404.html` work, re-run STRICT_404 against satisfecho.de to close the production gap called out in the baseline. Landing on amvara3 stayed healthy through the change.
7. **URLs tested:**
   1. http://127.0.0.1:8765/
   2. http://127.0.0.1:8765/features
   3. http://127.0.0.1:8765/pricing
   4. http://127.0.0.1:8765/about
   5. http://127.0.0.1:8765/news
   6. http://127.0.0.1:8765/terms
   7. http://127.0.0.1:8765/robots.txt
   8. http://127.0.0.1:8765/sitemap.xml
   9. http://127.0.0.1:8765/this-page-definitely-missing-seo-502
   10. http://127.0.0.1:8765/blog
   11. http://127.0.0.1:14202/
   12. https://satisfecho.de/ (informational only)
   13. https://satisfecho.de/this-page-definitely-missing-seo-502 (informational only)
8. **Relevant log excerpts:**
```
SEO prerender smoke against http://127.0.0.1:8765 (STRICT_404)
  /features: status=200 ... h1="Everything Satisfecho offers" ...
  /this-page-definitely-missing-seo-502: status=404 h1="Page not found"
  /blog: status=301 location=/news
SEO prerender smoke: OK
>>> RESULT: Landing page shows version and demo restaurant card. (2.3.7 e94349cae)
Application bundle generation complete. [1.124 seconds] - 2026-12-05T13:34:04.204Z
```
