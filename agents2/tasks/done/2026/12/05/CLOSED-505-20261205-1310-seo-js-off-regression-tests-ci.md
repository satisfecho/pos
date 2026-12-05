---
## Closing summary (TOP)

- **What happened:** Issue #505 added JS-off SEO regression tests and a CI gate under epic #502.
- **What was done:** Extended prerender smoke from registry SSOT; added `test:seo-js-off` and GHA workflow; gate accepts `index.csr.html` SPA shell after locale prerender.
- **What was tested:** JS-off CI helper (STRICT_404, robots/sitemap, filled app-root), SPA shell layout, landing version, docs - overall **PASS**.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-05 14:47
---

# SEO: JS-off regression tests in CI

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/505
- **505**
- **Epic:** #502

## Status
- **Implemented:** 2026-12-05T14:50:00Z - JS-off CI gate accepts `index.csr.html` after #506 locale prerender
- **Previous test:** 2026-12-05T14:39:30Z - FAIL (required root `index.html` missing after production-static)

## Problem / goal
See GitHub #505. Short slice under epic #502. Do not expand into full #502 phases.

## High-level instructions for coder
- Work on development branch; sync before edits (./scripts/git-sync-development.sh).
- Implement only #505 acceptance criteria.
- Coordinate with #501 / other SEO FEATs; no Redmine/customer names in public copy.
- Prefer extending existing Milestone 1 SEO/prerender work over rewrites.

## Acceptance Criteria
- [x] Match #505 checklist (JS-off asserts; fail on empty SPA shell; STRICT_404 unknown path; robots/sitemap not HTML)
- [x] Docs/smoke as stated on the issue (`test:seo-js-off` + GHA workflow)
- [x] `npm run test:seo-js-off` succeeds after plain `production-static` build without copying root `index.html` (accept SPA shell `index.csr.html` + `en/index.html`)

## Notes
- Labels: enhancement, agent:wip
- Extended `front/scripts/test-seo-prerender.mjs` from registry SSOT (unique title/description, H1, canonical).
- Added `npm run test:seo-js-off` (`run-seo-js-off-ci.mjs`) and `.github/workflows/seo-js-off.yml`.
- Aligned `manual-usuario` registry H1 with prerendered page copy.
- **Fix after tester FAIL:** `run-seo-js-off-ci.mjs` no longer requires root `index.html`. After #506, Angular emits `index.csr.html` + `/{lang}/index.html` (nginx already falls back to `index.csr.html`). Gate now requires SPA shell (`index.html` or `index.csr.html`) and `en/index.html`.

## Testing instructions

1. **JS-off CI helper (STRICT_404 against production-static dist; no manual index copy):**
   ```bash
   # Optional refresh if dist is stale:
   # docker exec -w /app pos-front npm run build -- --configuration production-static
   docker exec -w /app -e SEO_STATIC_PORT=8765 pos-front npm run test:seo-js-off
   # Expect: SPA shell=index.csr.html (or index.html), SEO prerender / JS-off smoke: OK, SEO JS-off CI: OK
   # Fail if helper exits 1 on Missing …/index.html only (that gate is obsolete)
   ```

2. **Or host-side (from repo `front/` with existing dist):**
   ```bash
   cd front && SEO_STATIC_PORT=8765 npm run test:seo-js-off
   ```

3. **Empty-shell failure mode (optional):** Against `ng serve` / soft SPA without prerender HTML, `STRICT_404=0 npm run test:seo-prerender` should FAIL on empty `app-root` for marketing URLs.

4. **Landing regression:**
   ```bash
   BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front
   ```

5. **Docs:** Confirm `docs/0055-public-seo.md` and `docs/testing.md` mention `test:seo-js-off` and `.github/workflows/seo-js-off.yml`.

6. **Coder self-check (2026-12-05):** Step 1 PASS on amvara3 with existing production-static dist (`index.csr.html` + `en/index.html`, no root `index.html`).

## Prior test report (FAIL - for context)

- **Date/time (UTC):** 2026-12-05T14:37:48Z → 2026-12-05T14:39:30Z
- Root cause: CI gate required `dist/front/browser/index.html`; locale prerender no longer emits it.
- Addressed by accepting `index.csr.html` as SPA shell in `run-seo-js-off-ci.mjs`.

## Test report

- **Date/time (UTC):** 2026-12-05T14:46:27Z → 2026-12-05T14:47:30Z
- **Log window:** pos-front / pos-haproxy since 2026-12-05T14:46:00Z
- **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay live); HAProxy `BASE_URL=http://127.0.0.1:14202`; JS-off against `pos-front` dist on `:8765` (`SEO_STATIC_PORT=8765`)
- **What was tested:** JS-off CI helper after production-static (SPA shell `index.csr.html` + `en/index.html`, no root `index.html`); STRICT_404 prerender smoke; docs/workflow mentions; landing version smoke

### Results

1. **JS-off CI helper (`docker exec … npm run test:seo-js-off`)** - **PASS** - `SPA shell=index.csr.html`; marketing/feature URLs 200 with filled `app-root`; robots/sitemap non-HTML; unknown path 404; exit 0 (`SEO prerender / JS-off smoke: OK`, `SEO JS-off CI: OK`). No obsolete fail on Missing root `index.html`.
2. **SPA shell gate (dist layout)** - **PASS** - host dist has `index.csr.html` + `en/index.html`; no root `index.html`; helper accepts `index.csr.html`.
3. **Empty-shell failure mode (optional)** - **SKIP** - not required for retest of the index.csr.html gate; prior FAIL was unrelated to this path.
4. **Landing regression (`LANDING_VERSION_ONLY=1`)** - **PASS** - `http://127.0.0.1:14202/` shows version `2.3.9` + demo restaurant card; RESULT OK.
5. **Docs** - **PASS** - `docs/0055-public-seo.md` and `docs/testing.md` mention `test:seo-js-off` and `.github/workflows/seo-js-off.yml`; workflow file present.

### Overall: **PASS**

### Product owner feedback
The JS-off CI gate now matches the locale-prerender layout: it treats `index.csr.html` as the SPA shell and still enforces real prerender HTML, robots/sitemap types, and STRICT_404. Landing on the shared dev host remains healthy. Safe to close #505 for this slice under epic #502.

### URLs tested
1. `http://127.0.0.1:8765/en` (and other registry marketing/feature paths via smoke; in-container static server)
2. `http://127.0.0.1:8765/robots.txt`
3. `http://127.0.0.1:8765/sitemap.xml`
4. `http://127.0.0.1:8765/en/this-page-definitely-missing-seo-502` (expect 404)
5. `http://127.0.0.1:14202/` (landing version smoke; follows to locale home)

### Relevant log excerpts
```
SEO JS-off CI: SPA shell=index.csr.html
SEO prerender / JS-off smoke: OK
SEO JS-off CI: OK
>>> RESULT: Landing page shows version and demo restaurant card.
```
HAProxy (landing): `GET / HTTP/1.1` → 200 around 14:46:40Z on frontend_backend.
