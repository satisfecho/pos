# SEO Phase 2: Exhaustive SEO regression suite + CWV notes

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/516
- **516**

## Status
- **WIP → UNTESTED** after implementation (2026-12-05T23:35:00Z UTC).
- Local verify: `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` inside `pos-front` → prerender OK + exhaustive OK (135 URLs).

## Problem / goal
Extend automated SEO regression so **every** sitemap canonical (en/de/es) is checked, and document Core Web Vitals measurement (PSI / CrUX / field) without claiming ranking wins. Parent epic #512; builds on #505 `test:seo-prerender` / `test:seo-js-off`. Prefer landing after or with Phase 2 A/B/C pieces it asserts.

Docs: `docs/0114-seo-phase2-issues.md`, `docs/0055-public-seo.md`, `docs/seo-audit-baseline.md`, `docs/0117-seo-core-web-vitals.md`. Do **not** rebuild prerender architecture.

## High-level instructions for coder
- Read generated `sitemap.xml` and assert every canonical URL across en/de/es: HTTP 200 without redirect chains; meaningful initial HTML; correct `lang` + localized metadata; self-canonical; reciprocal hreflang; unique metadata; indexability; structured data where present; no broken internal links in that HTML.
- Assert sitemap has no private/transactional URLs.
- Run against production-static Docker image and document public-domain checks (coordinate with #513 live acceptance gate).
- Document CWV measurement procedure under `docs/`; record a dated snapshot; do not claim ranking outcomes from CWV alone.
- Prefer npm script (and CI where practical); failures must name URL + assertion.
- Out of scope: buying traffic, link schemes, guaranteeing rankings.
- Update CHANGELOG; work on **development**.

## What was implemented
- `front/scripts/test-seo-sitemap-exhaustive.mjs` + `npm run test:seo-sitemap`; hooked into `npm run test:seo-js-off` / GHA seo-js-off path.
- Regenerated `front/public/sitemap.xml` (135 locs; signup alias removed).
- Signup → register 301s: nginx, `serve-seo-static`, Angular `redirectTo`; signup dropped from prerender (#515 gap that blocked smoke).
- CWV procedure + dated snapshot (PSI API quota exhausted; no invented metrics): `docs/0117-seo-core-web-vitals.md`.
- Docs: `docs/0055-public-seo.md`, `docs/0114-seo-phase2-issues.md`, `docs/testing.md`, CHANGELOG.

## Testing instructions

1. **Required - SEO JS-off + exhaustive (production-static):**
   ```bash
   docker exec pos-front sh -c 'cd /app && SEO_JS_OFF_BUILD=1 npm run test:seo-js-off'
   ```
   Expect both `SEO prerender / JS-off smoke: OK` and `SEO exhaustive sitemap regression: OK (N URLs)` then `SEO JS-off CI: OK`.

2. **Exhaustive only (against an already-served static root):**
   ```bash
   # after production-static build + serve:seo-static on :8765
   docker exec pos-front sh -c 'cd /app && BASE_URL=http://127.0.0.1:8765 npm run test:seo-sitemap'
   ```

3. **Signup alias:** With STRICT_404 static server, `curl -sI http://127.0.0.1:8765/en/signup` → 301 Location `/en/register`. Sitemap must not list `/signup`.

4. **CWV docs (manual):** Open `docs/0117-seo-core-web-vitals.md`; confirm procedure + 2026-12-05 snapshot table (PSI quota noted). Optional: paste fresh PSI/GSC numbers - do not fail the task for missing field numbers.

5. **Optional public domain:** `BASE_URL=https://satisfecho.de npm run test:seo-sitemap --prefix front` after prod promote (coordinate with #513). Dev HAProxy may lack prerender - prefer static dist for this task.

6. **App up:** `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/en/` → 200.
