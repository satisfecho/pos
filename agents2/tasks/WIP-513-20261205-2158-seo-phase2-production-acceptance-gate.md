# SEO Phase 2: Production acceptance gate after deploy (P0)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/513
- **513**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only; do not implement epic as one FEAT)

## Status
- **WIP** after Test report **Overall: FAIL** (2026-12-05). Gate host checks OK; nested `test-seo-prerender.mjs` fails against live prod until #514/#515 (or gate/prerender decoupling) land on amvara9.
- Shipped on `development`: `front/scripts/test-seo-production-acceptance.mjs`, `scripts/seo-production-acceptance.sh`, npm `test:seo-production-acceptance`, Deploy to amvara9 post-smoke step, docs updates.

## Problem / goal
After each production deploy, run SEO regression against the **live** public domains and **fail acceptance** if critical checks fail. Builds on Phase 1 (#502 / #505 / #507). Do **not** rebuild prerender architecture - extend existing smoke/registry/deploy hooks.

Docs: `docs/0114-seo-phase2-issues.md`, `docs/0055-public-seo.md`, `docs/0110-seo-webmaster-submission-runbook.md`, `docs/seo-audit-baseline.md`.

## High-level instructions for coder
- Add a documented script/job that hits both `https://satisfecho.de` and `https://www.satisfecho.de`.
- Verify the deployed release SHA (landing footer / `app-version` / commit hash) matches the expected deploy.
- Assert HTTP status codes for marketing + discovery assets; Content-Types for `sitemap.xml`, `robots.txt`, `llms.txt` (not SPA HTML).
- Assert initial HTML without JavaScript has meaningful body, title, and H1.
- Assert sitemap URLs reachable; canonicals; robots meta / `robots.txt`; real HTTP 404 for unknown marketing paths; consistent www vs non-www redirects.
- Fetch as a normal client and with a crawler-like User-Agent.
- Wire into Deploy to amvara9 post-deploy smoke (or a required follow-up check) so a bad SEO deploy fails loudly.
- Investigate why external retrieval still shows old homepage title / empty body after deploy (cache, hostname, bot wall, wrong URL, stale CDN, etc.); document findings and fix if in-repo.
- Out of scope: new SSR stack; claiming ranking lifts without GSC/Bing evidence.
- Work on **`development`**. Prefer extending existing `test:seo-*` / deploy scripts over new frameworks.
- Acceptance: documented command (and CI/deploy hook) fails on critical SEO regressions; both hosts covered; stale-title discrepancy explained (and fixed if our stack); tester can re-run with public URLs only.
- **Still required before UNTESTED:** documented `./scripts/seo-production-acceptance.sh` must exit 0 against live hosts without `SEO_SKIP_PRERENDER_SMOKE` (fix nested smoke coupling to undeployed #514/#515 expectations, or promote those slices to amvara9 first).

## Implementation notes
- Gate hits both hosts; asserts discovery Content-Types, JS-off title/H1/app-root, apex canonicals, 404, Googlebot parity, www/apex release fingerprint match; then runs existing `test-seo-prerender.mjs` STRICT_404 on apex.
- Optional `EXPECTED_COMMIT` / `EXPECTED_VERSION` pin the landing footer / `app-version` (set by Deploy CI from `github.sha`).
- Stale empty-shell title: live HTML is prerendered + `no-cache`; old reports match pre-prerender baseline or redirect-not-followed / third-party cache. Documented in `docs/0055-public-seo.md`.

## Handoff log

- **Handoff (`012-feature-coder-handoff.md`, 2026-12-05T23:50Z, Cursor):** `./scripts/git-sync-development.sh` (OK). **#513** **OPEN**, labels **`enhancement`**, **`agent:wip`**. Embedded **Test report** **Overall: FAIL** (documented command + nested STRICT_404). Re-checked: `origin/development` @ **`6177bf488`**, live prod fingerprint still **`3283cc7a5` / 2.3.13**; gate still always nests `test-seo-prerender.mjs` with tip expectations. **Remain WIP** - **no** `WIP-513-…` → `UNTESTED-*`; **no** `gh issue edit 513 --add-label "agent:untested"`. Deploy/prerender coupling per **012** / **`docs/agent-loop.md`**: feature coder must decouple nested smoke or promote #514+#515 + green amvara9, then re-hand off (or archive per Deploy-blocker archive if cycling continues).

## Testing instructions

1. From repo root (public URLs only; no login):
   ```bash
   ./scripts/seo-production-acceptance.sh
   ```
   Expect exit 0 and `SEO production acceptance: OK` for both `https://satisfecho.de` and `https://www.satisfecho.de`.

2. Confirm critical assertions in the log:
   - `/robots.txt`, `/sitemap.xml`, `/llms.txt` are not HTML
   - `/en` (and samples) have title, H1, non-empty `app-root`, canonical under `https://satisfecho.de`
   - unknown marketing path returns HTTP 404
   - Googlebot UA matches normal UA (title/H1)
   - apex vs www version/commit fingerprints match
   - nested STRICT_404 prerender smoke ends OK

3. Optional release pin (should match live footer when that SHA is deployed):
   ```bash
   EXPECTED_COMMIT=3283cc7a5 EXPECTED_VERSION=2.3.13 ./scripts/seo-production-acceptance.sh
   ```
   Wrong commit should fail loudly.

4. Confirm Deploy workflow wires the gate: `.github/workflows/deploy-amvara9.yml` step **SEO production acceptance (apex + www)** after the landing/API smoke.

5. Docs skim: `docs/0055-public-seo.md` (*Production acceptance gate*), `docs/0114-seo-phase2-issues.md`, `docs/seo-audit-baseline.md` post-prerender note.

## Test report

- **Date/time (UTC):** 2026-12-05T22:13:15Z start; 2026-12-05T22:14:01Z end
- **Log window:** N/A for containers (public URL gate only); live prod `api/health` 200 on apex + www
- **Environment:** branch `development` @ `63cd6f7b9`; public `BASE_URL` hosts `https://satisfecho.de`, `https://www.satisfecho.de`; live release fingerprint `version=2.3.13 commit=3283cc7a5` (prod not yet on tip of development)
- **What was tested:** Documented `./scripts/seo-production-acceptance.sh`; critical host assertions; wrong/correct `EXPECTED_COMMIT` pin; Deploy workflow wiring; docs skim for #513

### Results

1. **Documented acceptance command exits 0** - **FAIL**  
   `./scripts/seo-production-acceptance.sh` → exit 1, `SEO production acceptance: FAILED`. Host-level gate for apex + www completes cleanly, then nested `test-seo-prerender.mjs` STRICT_404 fails (see below). With `SEO_SKIP_PRERENDER_SMOKE=1` the same script exits 0 (`SEO production acceptance: OK`), confirming failure is only the nested smoke.

2. **Critical host assertions (discovery, title/H1/app-root, 404, Googlebot, fingerprints)** - **PASS**  
   Both hosts: `robots.txt`/`sitemap.xml`/`llms.txt` non-HTML; `/en` title + H1 + `app-root=14207` + apex canonical + `index,follow`; unknown path HTTP 404; Googlebot title matches normal UA; www vs apex `2.3.13` / `3283cc7a5` match.

3. **Nested STRICT_404 prerender smoke ends OK** - **FAIL**  
   Failures against live prod HTML from development tip expectations: EN H1 still `Reduce your application costs by 50%.` (expects #514 `Open-source POS system for restaurants`); `/de`/`/es` `html lang` stays `en`, missing localized titles/descriptions/`og:locale`; sitemap still lists `/signup`; `/signup` → `/en/signup` (not `/en/register`); `/{lang}/signup` returns 200. These match undeployed #514/#515 work, not a host-check bug in the #513 gate itself.

4. **Wrong `EXPECTED_COMMIT` fails loudly** - **PASS**  
   `EXPECTED_COMMIT=deadbeef1 EXPECTED_VERSION=2.3.13` → exit 1 with `FAIL: https://satisfecho.de commit expected prefix deadbeef1 got 3283cc7a5` (and www).

5. **Deploy workflow wires the gate** - **PASS**  
   `.github/workflows/deploy-amvara9.yml` step **SEO production acceptance (apex + www)** after smoke; sets short `EXPECTED_COMMIT` from `github.sha` and runs `bash scripts/seo-production-acceptance.sh`.

6. **Docs skim** - **PASS**  
   `docs/0055-public-seo.md` *Production acceptance gate after deploy (#513)* + stale-title findings; `docs/0114-seo-phase2-issues.md` acceptance command; `docs/seo-audit-baseline.md` post-prerender note; `docs/0001-ci-cd-amvara9.md` mentions the gate.

### Overall: **FAIL**

Failed criteria: (1) documented command exit 0; (3) nested STRICT_404 prerender smoke.

**Root cause for coder:** Gate host checks are sound on current prod, but the gate always spawns `test-seo-prerender.mjs`, which on `development` already asserts #514 localized meta/H1 and #515 signup→register while production is still `3283cc7a5` (Phase 1 H1 / signup behaviour). Until those land on amvara9 (or the nested smoke is scoped so #513 can pass against the currently deployed baseline), the documented public-URL command cannot exit 0 from this branch tip. Recommend: ship/test #514+#515 (or harden gate/prerender coupling) then re-run acceptance without `SEO_SKIP_PRERENDER_SMOKE`.

### Product owner feedback

The production acceptance gate is wired and useful: apex and www discovery assets, JS-off shells, 404s, bot parity, and release fingerprints look healthy on live Satisfecho today. The remaining blocker is coupling the post-deploy gate to newer locale/signup prerender expectations that are not live yet, so CI would fail the same way if this tip deployed before #514/#515. Fix the coupling or promote the dependent SEO slices, then re-verify the one-command gate.

### URLs tested

1. https://satisfecho.de/api/health
2. https://www.satisfecho.de/api/health
3. https://satisfecho.de/ (302 → /en/)
4. https://satisfecho.de/robots.txt
5. https://satisfecho.de/sitemap.xml
6. https://satisfecho.de/llms.txt
7. https://satisfecho.de/en
8. https://satisfecho.de/en/features
9. https://satisfecho.de/en/pricing
10. https://satisfecho.de/en/about
11. https://satisfecho.de/en/this-page-definitely-missing-seo-502
12. https://www.satisfecho.de/robots.txt
13. https://www.satisfecho.de/sitemap.xml
14. https://www.satisfecho.de/llms.txt
15. https://www.satisfecho.de/en
16. https://www.satisfecho.de/en/features
17. https://www.satisfecho.de/en/pricing
18. https://www.satisfecho.de/en/about
19. https://www.satisfecho.de/en/this-page-definitely-missing-seo-502
20. Nested prerender also hit apex `/de`, `/es`, `/en/signup`, `/signup`, feature samples, etc. (via `test-seo-prerender.mjs`)

### Relevant log excerpts

```
seo-production-acceptance: EXPECTED_COMMIT='(unset)' EXPECTED_VERSION='(unset)'
=== Host https://satisfecho.de ===
  /en: status=200 title="Satisfecho POS — Open-source restaurant point of" h1="Reduce your application costs by 50%." app-root=14207 canonical=https://satisfecho.de/en
  release: version=2.3.13 commit=3283cc7a5
www vs apex release fingerprints match.
FAIL: /en H1 missing "Open-source POS system for restaurants" (got "Reduce your application costs by 50%.")
FAIL: /de html lang expected "de" got "en"
FAIL: sitemap must not list /signup (canonical is /register)
FAIL: /signup redirect location should be /en/register (got "/en/signup")
SEO prerender / JS-off smoke: FAILED
FAIL: test-seo-prerender.mjs exited 1
SEO production acceptance: FAILED
```

Wrong pin excerpt:
```
FAIL: https://satisfecho.de commit expected prefix deadbeef1 got 3283cc7a5
```
