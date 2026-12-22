# Open PR: land @angular/router 22.3.4 bump

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/670
- **670**
- **Open PR (Dependabot):** https://github.com/satisfecho/pos/pull/664
- **PR:** Bump `@angular/router` 22.3.3 → 22.3.4 in `/front` (base `development`, MERGEABLE, patch)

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
