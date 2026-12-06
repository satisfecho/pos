---
## Closing summary (TOP)

- **What happened:** SEO Phase 2 production acceptance gate for live apex+www was implemented, recovered after autoshelve loss, and verified PASS by the tester.
- **What was done:** Restored `scripts/seo-production-acceptance.sh` and `front/scripts/test-seo-production-acceptance.mjs`, decoupled nested tip-of-tree prerender smoke to opt-in (`SEO_RUN_PRERENDER_SMOKE=1`), wired Deploy amvara9 post-smoke step, and documented the gate.
- **What was tested:** Default gate exit 0 on satisfecho.de + www; wrong `EXPECTED_COMMIT` fails; correct pin passes; deploy hook and docs present - Overall PASS.
- **Why closed:** All acceptance criteria passed; nested STRICT_404 remains correctly opt-in for #514/#515 follow-ups.
- **Closed at (UTC):** 2026-12-06 00:04
---

# SEO Phase 2: Production acceptance gate after deploy (P0)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/513
- **513**
- **Parent epic:** https://github.com/satisfecho/pos/issues/512 (tracking only; do not implement epic as one FEAT)

## Status
- **CLOSED** (2026-12-06T00:04:06Z): Tester overall PASS; production acceptance gate verified on live apex+www.
- **UNTESTED** (2026-12-06): Restored gate scripts lost to agent-host autoshelve; **decoupled** nested tip-of-tree `test-seo-prerender.mjs` from the default path so documented `./scripts/seo-production-acceptance.sh` exits 0 against live prod without `SEO_SKIP_PRERENDER_SMOKE`.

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

## Implementation notes
- Restored from autoshelve `wip/agent-host-autoshelve-20261205T2219Z` / `42f01c948`: `front/scripts/test-seo-production-acceptance.mjs`, `scripts/seo-production-acceptance.sh`, npm `test:seo-production-acceptance`, Deploy step, docs.
- **Decoupling fix:** Default gate = host checks only. Nested tip-of-tree STRICT_404 (`test-seo-prerender.mjs`) is **opt-in** via `SEO_RUN_PRERENDER_SMOKE=1` (after #514/#515 live). Tip assertions stay in `npm run test:seo-js-off` against the build. `SEO_SKIP_PRERENDER_SMOKE=1` still force-disables nesting.
- Optional `EXPECTED_COMMIT` / `EXPECTED_VERSION` pin the landing footer / `app-version` (set by Deploy CI from `github.sha`).
- Stale empty-shell title: live HTML is prerendered + `no-cache`; old reports match pre-prerender baseline or redirect-not-followed / third-party cache. Documented in `docs/0055-public-seo.md`.

## Handoff log

- **Handoff (`012-feature-coder-handoff.md`, 2026-12-05T23:50Z, Cursor):** Remain WIP - nested smoke coupling.
- **Coder (2026-12-06):** Recovered lost scripts; decoupled nested prerender; verified `./scripts/seo-production-acceptance.sh` exit 0 on live apex+www; wrong pin fails; correct pin OK. Ready for tester.

## Testing instructions

### What to verify
1. Documented acceptance command exits 0 against live public hosts (default path, no skip flags).
2. Critical host assertions: discovery Content-Types, JS-off title/H1/app-root, apex canonicals, HTTP 404, Googlebot parity, www vs apex fingerprints.
3. Wrong `EXPECTED_COMMIT` fails loudly; correct pin for live release passes.
4. Deploy workflow wires the gate after landing/API smoke.
5. Nested tip prerender is **not** required for default green; optional `SEO_RUN_PRERENDER_SMOKE=1` may still fail on current prod until #514/#515 deploy (expected).

### How to test
```bash
# From repo root (public URLs only; no login)
./scripts/seo-production-acceptance.sh
# Expect: exit 0, "SEO production acceptance: OK"

# Wrong pin must fail
EXPECTED_COMMIT=deadbeef1 EXPECTED_VERSION=2.3.13 ./scripts/seo-production-acceptance.sh
# Expect: exit 1

# Correct pin for current live fingerprint (adjust if prod moved)
EXPECTED_COMMIT=3283cc7a5 EXPECTED_VERSION=2.3.13 ./scripts/seo-production-acceptance.sh
# Expect: exit 0

# Optional tip nesting (may FAIL on current prod - not a #513 gate regression)
# SEO_RUN_PRERENDER_SMOKE=1 ./scripts/seo-production-acceptance.sh
```

Confirm `.github/workflows/deploy-amvara9.yml` step **SEO production acceptance (apex + www)** and docs: `docs/0055-public-seo.md`, `docs/0114-seo-phase2-issues.md`, `docs/seo-audit-baseline.md`, `docs/0001-ci-cd-amvara9.md`, `docs/testing.md`.

### Pass/fail criteria
- **Pass:** Default `./scripts/seo-production-acceptance.sh` exit 0 on apex+www; wrong commit pin exit 1; deploy + docs present.
- **Fail:** Default command exit non-zero on healthy live hosts; missing deploy hook; gate still requires tip-of-tree nested smoke to green.

## Test report

- **Date/time (UTC):** 2026-12-06T00:03:52Z start; 2026-12-06T00:04:06Z end
- **Log window:** public HTTP fetches only (no local Docker stack required for this gate)
- **Environment:** branch `development`; public `BASE_URL` hosts `https://satisfecho.de` and `https://www.satisfecho.de`; scripts from local tree (`scripts/seo-production-acceptance.sh`, `front/scripts/test-seo-production-acceptance.mjs`)
- **What was tested:** Default production acceptance gate; wrong vs correct `EXPECTED_COMMIT` pin; deploy workflow step wiring; docs references; optional nested `SEO_RUN_PRERENDER_SMOKE=1` (expected not required for green)

### Results
1. Default `./scripts/seo-production-acceptance.sh` exit 0 on apex+www - **PASS** - output ends with `SEO production acceptance: OK`; live release `version=2.3.13 commit=3283cc7a5` on both hosts
2. Critical host assertions (discovery Content-Types, JS-off title/H1/app-root, apex canonicals, HTTP 404, Googlebot parity, www vs apex fingerprints) - **PASS** - robots/sitemap/llms non-HTML; `/en` title/H1/app-root populated; 404 on missing path; bot title matches normal; fingerprints match
3. Wrong `EXPECTED_COMMIT` fails loudly - **PASS** - `EXPECTED_COMMIT=deadbeef1 EXPECTED_VERSION=2.3.13` exit 1 with `commit expected prefix deadbeef1 got 3283cc7a5`
4. Correct pin for live release passes - **PASS** - `EXPECTED_COMMIT=3283cc7a5 EXPECTED_VERSION=2.3.13` exit 0
5. Deploy workflow wires gate after smoke - **PASS** - `.github/workflows/deploy-amvara9.yml` step `SEO production acceptance (apex + www)` runs `bash scripts/seo-production-acceptance.sh` with short SHA + package version
6. Nested tip prerender not required for default green - **PASS** - default path logs `Skipping nested tip-of-tree prerender smoke (default)`; `SEO_RUN_PRERENDER_SMOKE=1` fails on current prod (localized meta / signup→register) as expected for #514/#515 follow-ups, without breaking the #513 default gate
7. Docs present - **PASS** - references in `docs/0055-public-seo.md`, `docs/0114-seo-phase2-issues.md`, `docs/seo-audit-baseline.md`, `docs/0001-ci-cd-amvara9.md`, `docs/testing.md`; npm script `test:seo-production-acceptance`

### Overall: **PASS**

### Product owner feedback
The live gate is usable without skip flags and fails deploy loudly when the release pin is wrong. Default coverage on apex and www is solid for discovery assets and JS-off HTML. Tip-of-tree nested STRICT_404 remains correctly opt-in until localization/canonical follow-ups ship.

### URLs tested
1. https://satisfecho.de/
2. https://satisfecho.de/robots.txt
3. https://satisfecho.de/sitemap.xml
4. https://satisfecho.de/llms.txt
5. https://satisfecho.de/en
6. https://satisfecho.de/en/features
7. https://satisfecho.de/en/pricing
8. https://satisfecho.de/en/about
9. https://satisfecho.de/en/this-page-definitely-missing-seo-502
10. https://www.satisfecho.de/
11. https://www.satisfecho.de/robots.txt
12. https://www.satisfecho.de/sitemap.xml
13. https://www.satisfecho.de/llms.txt
14. https://www.satisfecho.de/en
15. https://www.satisfecho.de/en/features
16. https://www.satisfecho.de/en/pricing
17. https://www.satisfecho.de/en/about
18. https://www.satisfecho.de/en/this-page-definitely-missing-seo-502
(plus sampled sitemap `/en/` locs and optional nested-smoke paths under `SEO_RUN_PRERENDER_SMOKE=1`)

### Relevant log excerpts (last section)
```
seo-production-acceptance: EXPECTED_COMMIT='(unset)' EXPECTED_VERSION='(unset)'
...
release: version=2.3.13 commit=3283cc7a5
www vs apex release fingerprints match.
Skipping nested tip-of-tree prerender smoke (default).
SEO production acceptance: OK

EXPECTED_COMMIT=deadbeef1 ... FAIL: ... commit expected prefix deadbeef1 got 3283cc7a5
SEO production acceptance: FAILED  (exit 1)

EXPECTED_COMMIT=3283cc7a5 EXPECTED_VERSION=2.3.13
SEO production acceptance: OK

SEO_RUN_PRERENDER_SMOKE=1 ... SEO prerender / JS-off smoke: FAILED
FAIL: test-seo-prerender.mjs exited 1
(expected for tip nesting on current prod; not a #513 default-gate regression)
```
