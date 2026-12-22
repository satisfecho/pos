# Open PR: land @angular/router 22.3.4 bump

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/670
- **670**
- **Open PR (Dependabot):** https://github.com/satisfecho/pos/pull/664
- **PR:** Bump `@angular/router` 22.3.3 → 22.3.4 in `/front` (base `development`, MERGEABLE, patch)

## Status
- **WIP → UNTESTED:** Coordinated Angular 22.3.4 land on `development` (router peers); Dependabot #664 superseded (router-only bump broke `npm ci`).
- Also restored `typescript` **6.0.3** (Angular 22 peer `>=6.0 <6.1`). The prior `7.1.2` pin from #667 already broke `npm ci` on `development` (pre-existing; not introduced by #664).

## Problem / goal
Human asked to review and **finish** the open PR: get the Angular router patch bump onto **`development`** (merge or equivalent land), then close out #670 when done.

PR #664 is Dependabot patch/minor scope (not a major). Local **017** steward will not auto-merge while CI is red. As of 2026-12-22: checks **npm-audit** and **seo-js-off** FAIL; CodeQL / Analyze / pip-audit PASS.

Docs: `docs/0131-open-prs-status.md`, `agents2/017-dependabot-steward.md`, exact pins `.cursor/rules/npm-exact-pins-supply-chain.mdc`.

## High-level instructions for coder
- Sync **`development`** first (`./scripts/git-sync-development.sh`).
- Goal: land `@angular/router@22.3.4` (exact pin) on **`development`** with a healthy front build — either squash-merge **#664** once checks are green, or apply the same bump on `development` and close/supersede #664.
- Before merge: inspect failing **npm-audit** and **seo-js-off** on #664. Fix only if the bump introduced them; if they are pre-existing on `development`, note that and do not expand into unrelated audit/SEO refactors unless they block merge.
- Keep Angular **framework** packages coherent: today most `@angular/*` are **22.3.3** (`@angular/ssr` 22.3.2, CLI/build 22.3.1). Prefer bumping only what the PR/peer set requires; do not invent a full framework major upgrade. If peers force aligning other `@angular/*` to 22.3.4, do a coordinated exact-pin set and refresh the lockfile in the front container (`npm ci --ignore-scripts` only; never host `npm install`).
- Run `python3 scripts/check-npm-exact-pins.py` after dependency edits. Confirm `pos-front` rebuild succeeds (no TS/NG bundle failure in Docker logs). Smoke landing (`BASE_URL` via HAProxy).
- Prefer Dependabot/017 path when possible (`@dependabot rebase` / squash-and-merge) once green; otherwise land on `development` and close the superseded PR with a short note.
- Work on **`development`**. Not `production-urgent` unless CI/security labels escalate.
- After tester PASS and closer CLOSED, closer closes #670 if delivery is complete.

## What shipped
- Bumped exact pins: `@angular/{common,compiler,core,forms,platform-browser,platform-server,router,compiler-cli}` **22.3.3 → 22.3.4** (router peers require matching common/core/platform-browser).
- Left `@angular/ssr` **22.3.2**, `@angular/build` / `@angular/cli` **22.3.1** (no 22.3.4 ssr; CLI/build not required by router peers).
- Restored `typescript` **6.0.3** so `npm ci` resolves against `@angular/build` peer `typescript@>=6.0 <6.1`.
- Regenerated `front/package-lock.json` in the front container; `python3 scripts/check-npm-exact-pins.py` OK; `npm ci --ignore-scripts` OK in a clean dir.
- Did **not** squash-merge #664 (router-only lock was invalid). Landed equivalent+peer fix on `development` and close/supersede #664.

**Delivery:** complete

## Testing instructions
1. Confirm versions in `front/package.json`: `@angular/router` and framework packages above are **22.3.4**; `typescript` is **6.0.3**.
2. `python3 scripts/check-npm-exact-pins.py` exits 0.
3. Front container: `docker logs --since 10m pos-front` shows **Application bundle generation complete** with no TS/NG failure (NG8113 unused-import warnings OK).
4. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` (or local HAProxy port) returns **200**. Optional: `BASE_URL=… LANDING_VERSION_ONLY=1 npm run test:landing-version` from `front/` with host Chrome/`PUPPETEER_EXECUTABLE_PATH`.
5. Confirm Dependabot PR **#664** is closed as superseded (not merged as-is).
6. After PASS, closer may close GitHub issue **#670**.
