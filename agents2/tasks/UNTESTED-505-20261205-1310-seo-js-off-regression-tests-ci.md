# SEO: JS-off regression tests in CI

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/505
- **505**
- **Epic:** #502

## Status
- **Implemented:** 2026-12-05T14:35:00Z - JS-off regression suite + CI workflow
- **ready-for-tester** / UNTESTED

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

## Notes
- Labels: enhancement, agent:planned
- Extended `front/scripts/test-seo-prerender.mjs` from registry SSOT (unique title/description, H1, canonical).
- Added `npm run test:seo-js-off` (`run-seo-js-off-ci.mjs`) and `.github/workflows/seo-js-off.yml`.
- Aligned `manual-usuario` registry H1 with prerendered page copy.

## Testing instructions

1. **JS-off CI helper (STRICT_404 against production-static dist):**
   ```bash
   # If dist is stale: docker exec -w /app pos-front npm run build -- --configuration production-static
   docker exec -w /app -e SEO_STATIC_PORT=8765 pos-front npm run test:seo-js-off
   # Expect: SEO prerender / JS-off smoke: OK and SEO JS-off CI: OK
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

6. **Coder self-check (2026-12-05):** Steps 1 and 4 PASS on amvara3 (`pos-front` dist + BASE_URL 14202).
