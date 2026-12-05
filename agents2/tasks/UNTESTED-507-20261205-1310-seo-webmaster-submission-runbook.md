# SEO: webmaster submission runbook

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/507
- **507**
- **Epic:** #502

## Status
- **Implemented:** 2026-12-05T14:32:54Z (re-ship; prior 010 trees were not committed on `development`)
- Labels: documentation, agent:untested

## Problem / goal
See GitHub #507. Short slice under epic #502. Do not expand into full #502 phases.

## High-level instructions for coder
- Work on development branch; sync before edits (./scripts/git-sync-development.sh).
- Implement only #507 acceptance criteria.
- Coordinate with #501 / other SEO FEATs; no Redmine/customer names in public copy.
- Prefer extending existing Milestone 1 SEO/prerender work over rewrites.

## Acceptance Criteria
- [x] Match #507 checklist (runbook under `docs/`; optional bounded IndexNow helper; no secrets in repo)
- [x] Docs/smoke as stated on the issue
- [x] Remaining manual actions listed on the issue (human-only checklist)

## What was shipped
- Runbook: `docs/0110-seo-webmaster-submission-runbook.md` (GSC / Bing / IndexNow / Brave)
- Helper: `front/scripts/indexnow-submit.mjs` + `npm run indexnow:submit` (explicit URLs, dedupe, max 50, retries; `DRY_RUN=1`)
- Nginx `text/plain` for `/.well-known/indexnow-key.txt` and root `/{key}.txt` when present on deploy host
- Cross-links: `docs/0055-public-seo.md`, `docs/README.md`, `docs/testing.md`, `docs/seo-audit-baseline.md`, `CHANGELOG.md`, `config.env.example`, `.gitignore`

## Testing instructions

1. Confirm runbook exists and has a **Human-only checklist**:
   ```bash
   test -f docs/0110-seo-webmaster-submission-runbook.md
   grep -n 'Human-only checklist' docs/0110-seo-webmaster-submission-runbook.md
   ```
2. Dry-run IndexNow helper (no network POST; key is fake):
   ```bash
   cd front && DRY_RUN=1 INDEXNOW_KEY=testkey12345678 npm run indexnow:submit -- \
     https://satisfecho.de/ https://satisfecho.de/features https://satisfecho.de/features
   ```
   Expect exit 0, **2** URLs after dedupe, payload with redacted key.
3. Reject bad host / short key:
   ```bash
   cd front && DRY_RUN=1 INDEXNOW_KEY=testkey12345678 npm run indexnow:submit -- https://example.com/ ; echo exit:$?
   # expect non-zero
   ```
4. Confirm nginx locations present:
   ```bash
   grep -n 'indexnow-key' front/nginx.conf
   ```
5. Landing smoke still OK (docs-only + script; no Angular route change):
   ```bash
   BASE_URL=http://127.0.0.1:4202 npm run test:landing-version --prefix front
   ```
   (or amvara3 `:14202` if that is the local stack)

## Notes
- Do **not** mark GSC/Bing verification complete without human confirmation on #507.
- IndexNow key must never be committed; use deploy-host file + `INDEXNOW_KEY`.
