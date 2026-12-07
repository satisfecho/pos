---
## Closing summary (TOP)

- **What happened:** SEO Phase 2 exhaustive sitemap regression suite and CWV measurement docs were delivered and tester-verified.
- **What was done:** Added `test:seo-sitemap` / exhaustive JS-off checks for all sitemap URLs, signup→register 301 cleanup, regenerated sitemap (135 locs), and documented CWV procedure with a dated snapshot (no invented metrics).
- **What was tested:** `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` PASS (prerender smoke + exhaustive OK for 135 URLs); signup 301s; CWV doc; app health - overall PASS.
- **Why closed:** All required tester criteria passed; optional live `satisfecho.de` exhaustive deferred to #513 gate.
- **Closed at (UTC):** 2026-12-06 01:34
---

# SEO Phase 2: Exhaustive SEO regression suite + CWV notes

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/516
- **516**

## Status
- **CLOSED** after tester PASS (2026-12-06T01:33:46Z UTC). See Test report.
- Prior: **WIP → UNTESTED** after implementation (2026-12-05T23:35:00Z UTC).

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

## Test report

1. **Date/time (UTC):** start 2026-12-06T01:33:04Z; end 2026-12-06T01:33:46Z. Log window: pos-front ~15m around the run. First attempt hit EADDRINUSE on :8765 (stale `serve-seo-static.mjs` pid 6949); killed and re-ran clean against fresh `production-static` dist.

2. **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style stack); HAProxy `http://127.0.0.1:14202`; SEO suite inside `pos-front` on `http://127.0.0.1:8765` (STRICT_404 static). Optional live `satisfecho.de` exhaustive not run (coordinate with #513).

3. **What was tested:** Required `SEO_JS_OFF_BUILD=1 npm run test:seo-js-off` (prerender smoke + exhaustive sitemap); signup→register 301s on en/de/es; sitemap has no `/signup` auth alias; CWV doc procedure + 2026-12-05 snapshot; app `/en/` health.

4. **Results:**
   - SEO prerender / JS-off smoke: **PASS** - `SEO prerender / JS-off smoke: OK` (clean re-run after freeing :8765).
   - SEO exhaustive sitemap regression: **PASS** - `SEO exhaustive sitemap regression: OK (135 URLs)` then `SEO JS-off CI: OK`.
   - Signup alias 301: **PASS** - `curl -sI http://127.0.0.1:8765/{en,de,es}/signup` → `301` `Location: /{en,de,es}/register`.
   - Sitemap excludes `/signup`: **PASS** - only `*/features/guided-signup` locs; 135 `<loc>` entries; no auth `/signup` path.
   - CWV docs: **PASS** - `docs/0117-seo-core-web-vitals.md` has procedure (PSI / CrUX / optional CI) and Snapshot 2026-12-05 table noting PSI API 429 / no invented metrics.
   - App up: **PASS** - `http://127.0.0.1:14202/en/` → 200; `/api/health` → 200.
   - Optional public-domain exhaustive: **N/A** - skipped pending #513 live gate / prod promote.
   - Contrast (UI colours): **N/A** - tooling/docs task; no chrome/branding colour change under test.

5. **Overall:** **PASS**

6. **Product owner feedback:** Exhaustive SEO regression is solid for CI: every sitemap URL is asserted JS-off with clear OK lines. Signup alias cleanup is correct and no longer blocks smoke. CWV doc is honest about quota and does not invent rankings; operators still need a manual PSI/GSC pass when quota allows.

7. **URLs tested:**
   1. `http://127.0.0.1:14202/en/` (HAProxy app)
   2. `http://127.0.0.1:14202/api/health`
   3. `http://127.0.0.1:8765/en/signup` (static STRICT_404)
   4. `http://127.0.0.1:8765/de/signup`
   5. `http://127.0.0.1:8765/es/signup`
   6. Suite-covered: all 135 sitemap locs under `http://127.0.0.1:8765` (en/de/es marketing/features/legal/etc.)

8. **Relevant log excerpts:**
```
SEO JS-off CI: serving /app/dist/front/browser on :8765
SEO prerender / JS-off smoke: OK
SEO exhaustive sitemap regression against http://127.0.0.1:8765 (origin=https://satisfecho.de)
SEO exhaustive sitemap regression: OK (135 URLs)
SEO JS-off CI: OK
HTTP/1.1 301 Moved Permanently
Location: /en/register
```

