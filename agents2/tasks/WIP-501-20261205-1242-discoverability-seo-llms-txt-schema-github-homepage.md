# Discoverability: SEO + agent listing (sitemap, llms.txt, schema, GitHub homepage)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/501
- **501**

## Status
- **TESTING → WIP:** Tester FAIL (2026-12-05). Local amvara3 crawl/landing OK on dirty tree; production Accept FAIL; SEO assets still uncommitted on `development`.
- GitHub repo homepage already `https://satisfecho.de` (confirmed). Topics unchanged.

## Problem / goal
Improve web search and AI/agent discoverability for Satisfecho POS (brand name collides with common Spanish "satisfecho"). Ship crawl assets, machine-readable product cards, GitHub homepage, and a short directory/submission checklist - without buying backlinks or renaming the brand.

Refs: `docs/0055-public-seo.md`, `front/public/robots.txt`, `front/public/sitemap.xml`, `front/nginx.conf`, `front/src/app/services/seo.service.ts`, `front/src/index.html`. Related: #500 (news/blog).

## High-level instructions for coder
- Work on **`development`**. Do not invent fake backlinks or third-party accounts; checklist docs may note human-only Search Console / directory submissions.
- **Crawl / SEO:** Ensure `front/public/sitemap.xml` covers core marketing URLs (`/`, `/features` + key slugs, `/about`, `/pricing`, register/signup, `/news` + posts, legal). Update `robots.txt` Allow lines if needed. Strengthen landing titles/descriptions with POS / restaurant keywords (English crawler copy OK per 0055). Add JSON-LD `SoftwareApplication` (optional `Organization`) on the public shell - name, URL, description, AGPL, offer, sameAs GitHub. Extend `docs/0055-public-seo.md` with verify steps.
- **Agent listing:** Add public `/llms.txt` served as real text (nginx exact location like robots/sitemap, not SPA fallback); optional `/.well-known/llms.txt`. Content: what Satisfecho is, demo URL, GitHub, self-host, key features, pricing, MCP status if applicable - no secrets, no customer names, no Redmine. Short README section pointing assistants at `llms.txt` + satisfecho.de.
- **GitHub surface:** Set repo homepage to `https://satisfecho.de` (human comment already notes this may be done; confirm). Keep useful topics.
- **Directory checklist (docs only):** Short list under 0055 or a small discoverability doc (AlternativeTo, Product Hunt, OpenAlternative, SaaSHub, Bing/Google webmaster - human submits). Brand query strategy: always "Satisfecho POS" / "open-source restaurant POS".
- Optional: cheap 008-style sitemap drift signal only if it stays small; prefer solid assets first.
- **Out of scope:** buying links, renaming brand, guaranteeing search rank, auto-login to Search Console.
- **Accept:** after deploy, `llms.txt` is `text/plain`; sitemap has `/pricing` and `/news`; JSON-LD on homepage shell; GitHub homepage URL set; docs updated; smoke robots/sitemap/llms/meta.

## What was implemented
- `front/public/sitemap.xml`: added `/pricing`, `/signup` (news posts already present).
- `front/public/robots.txt`: Allow for about/pricing/news/blog/llms paths.
- `front/public/llms.txt` + nginx exact locations for `/llms.txt` and `/.well-known/llms.txt` (alias; ng serve may 404 well-known).
- `front/src/index.html`: POS-focused title/description; JSON-LD `@graph` Organization + SoftwareApplication (AGPL, free offer, sameAs GitHub).
- `front/src/app/services/seo.service.ts`: `/pricing` marketing page; stronger POS keywords on core routes.
- Docs: `docs/0055-public-seo.md` verify + directory checklist; README discoverability blurb; CHANGELOG Unreleased; `docs/README.md` index row.
- GitHub homepage confirmed `https://satisfecho.de`.

## Testing instructions

1. **Static crawl files (dev HAProxy, e.g. `http://127.0.0.1:14202`):**
   ```bash
   BASE=http://127.0.0.1:14202
   curl -sI "$BASE/robots.txt"    # expect text/plain, 200
   curl -sI "$BASE/sitemap.xml"   # expect text/xml or application/xml, 200
   curl -sI "$BASE/llms.txt"      # expect text/plain, 200
   curl -s "$BASE/sitemap.xml" | grep -E 'pricing|/news'
   curl -s "$BASE/llms.txt" | head -n 15
   ```
2. **Homepage shell:** `curl -s "$BASE/" | grep -E 'Satisfecho POS|application/ld\+json|SoftwareApplication'` - title/meta and JSON-LD present.
3. **Landing smoke:** `BASE_URL=$BASE PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs` (or `npm run test:landing-version` from `front/` with Chrome available).
4. **After production deploy:** `curl -sI https://satisfecho.de/llms.txt` and `https://satisfecho.de/.well-known/llms.txt` both `text/plain`; sitemap includes pricing/news.
5. **Optional:** Confirm GitHub repo homepage remains `https://satisfecho.de` (`gh api repos/satisfecho/pos --jq .homepage`).

## Test report

1. **Date/time (UTC):** start 2026-12-05T12:53:49Z, end 2026-12-05T12:54:58Z. Log window: pos-front last ~15m (no Angular/TS build errors tied to this change).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay in use); `BASE_URL=http://127.0.0.1:14202`; branch `development` (HEAD `185f6ba06`). Production spot-check: `https://satisfecho.de`.
3. **What was tested:** Static crawl files (robots/sitemap/llms), homepage title/meta/JSON-LD, landing Puppeteer smoke, GitHub homepage API, production Accept signals for llms/sitemap/schema after deploy.
4. **Results:**
   - Dev `/robots.txt` 200 `text/plain` with Allow for pricing/news/llms: **PASS** (curl -sI / content).
   - Dev `/sitemap.xml` 200 `text/xml` includes `/pricing` and `/news`: **PASS**.
   - Dev `/llms.txt` 200 `text/plain` with Satisfecho POS content: **PASS**.
   - Dev `/.well-known/llms.txt`: **PASS (expected caveat)** - 404 on `ng serve` as documented in task/docs 0055; nginx alias is for prod image only.
   - Dev homepage shell title/meta + JSON-LD `Organization` + `SoftwareApplication` (AGPL offer, sameAs GitHub): **PASS**.
   - Landing smoke `test-landing-version.mjs`: **PASS** (version OK; demo card; login; sidebar).
   - GitHub repo homepage `https://satisfecho.de`: **PASS** (`gh api repos/satisfecho/pos --jq .homepage`).
   - Docs checklist / nginx exact locations present in tree: **PASS** (local working tree).
   - **Implementation committed on `development`:** **FAIL** - `front/public/llms.txt` and `.well-known/` are untracked; robots/sitemap/index.html/seo.service/nginx/docs/README/CHANGELOG still modified and not in HEAD. Cannot promote or deploy.
   - Production `https://satisfecho.de/llms.txt` and `/.well-known/llms.txt`: **FAIL** - both return `content-type: text/html` (SPA shell), not `text/plain`. Deploy of this change has not happened (and cannot until commit/push).
   - Production sitemap `/pricing` + `/news`: **FAIL** - no matches in live sitemap body.
   - Production homepage `SoftwareApplication` JSON-LD: **FAIL** - count 0 on live HTML.
5. **Overall:** **FAIL** (failed: uncommitted implementation; production llms text/plain; production sitemap pricing/news; production JSON-LD). Local amvara3 functional checks for the dirty tree would otherwise pass.
6. **Product owner feedback:** Discoverability assets look correct on the volume-mounted amvara3 front, but they are not on git `development` yet, so production still serves the SPA for `/llms.txt` and an older sitemap without pricing/news. Coder should commit and push the full set, then re-queue UNTESTED after (or with) deploy so Accept can be verified on satisfecho.de.
7. **URLs tested:**
   1. http://127.0.0.1:14202/robots.txt
   2. http://127.0.0.1:14202/sitemap.xml
   3. http://127.0.0.1:14202/llms.txt
   4. http://127.0.0.1:14202/.well-known/llms.txt
   5. http://127.0.0.1:14202/
   6. http://127.0.0.1:14202/dashboard (landing smoke)
   7. http://127.0.0.1:14202/my-shift
   8. http://127.0.0.1:14202/talk
   9. http://127.0.0.1:14202/staff/orders
   10. http://127.0.0.1:14202/tables
   11. http://127.0.0.1:14202/kitchen
   12. http://127.0.0.1:14202/bar
   13. http://127.0.0.1:14202/customers
   14. https://satisfecho.de/llms.txt
   15. https://satisfecho.de/.well-known/llms.txt
   16. https://satisfecho.de/sitemap.xml
   17. https://satisfecho.de/
8. **Relevant log excerpts:** Landing smoke ended with `>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.` Prod evidence: `curl -sI https://satisfecho.de/llms.txt` → `content-type: text/html`. Git evidence: `git status` shows `?? front/public/llms.txt` and `?? front/public/.well-known/` plus modified SEO files not in HEAD.

**Remediation for coder:** Commit and push all #501 files on `development` (llms.txt, .well-known, robots, sitemap, index.html, seo.service, nginx.conf, docs/0055, README, CHANGELOG). After promote/deploy to amvara9, re-verify prod `llms.txt` is `text/plain` and sitemap/JSON-LD Accept lines. Rename back to UNTESTED when ready.

