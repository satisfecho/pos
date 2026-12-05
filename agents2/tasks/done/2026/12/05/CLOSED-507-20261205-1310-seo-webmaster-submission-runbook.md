---
## Closing summary (TOP)

- **What happened:** SEO webmaster submission runbook (#507) was implemented and tester-verified as a docs/helper slice under epic #502.
- **What was done:** Shipped `docs/0110-seo-webmaster-submission-runbook.md`, IndexNow submit helper with dry-run/dedupe/host checks, nginx key locations, and cross-links; no secrets in repo.
- **What was tested:** Runbook checklist, IndexNow dry-run/reject paths, nginx locations, landing smoke, and no committed key - all PASS (2026-12-05T15:03Z on amvara3).
- **Why closed:** All acceptance criteria and tester checks passed; GSC/Bing/Brave account verification remains human-only as intended.
- **Closed at (UTC):** 2026-12-05 15:04
---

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

## Test report

1. **Date/time (UTC):** 2026-12-05T15:03:27Z start - 2026-12-05T15:03:44Z end. Log window: ~15m before end (`docker logs --since 15m`).
2. **Environment:** amvara3 stack (`pos-haproxy` on `127.0.0.1:14202`); branch `development` (synced). IndexNow helper via `docker exec pos-front`. Landing smoke: host Node + `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`. `BASE_URL=http://127.0.0.1:14202`.
3. **What was tested:** Runbook + Human-only checklist; IndexNow dry-run dedupe/redaction; bad host / short key rejection; nginx IndexNow key location; landing version smoke; cross-links / gitignore / no committed key file.
4. **Results:**
   - Runbook exists with Human-only checklist: **PASS** - `docs/0110-seo-webmaster-submission-runbook.md` line 24.
   - IndexNow dry-run (2 URLs after dedupe, key redacted, exit 0): **PASS** - `indexnow-submit: 2 URL(s)`, `"key": "[redacted]"`.
   - Reject bad host: **PASS** - exit 1, `host must be satisfecho.de`.
   - Reject short key: **PASS** - exit 1, `key must be 8-128 chars`.
   - nginx `indexnow-key` locations: **PASS** - `front/nginx.conf` lines 139-140 (`/.well-known/indexnow-key.txt`).
   - Landing smoke: **PASS** - footer `2.3.10 …`, Restaurant Demo card OK, exit 0.
   - No IndexNow key committed: **PASS** - only helper script tracked; `.gitignore` has `front/public/.well-known/indexnow-key.txt`.
5. **Overall:** **PASS**
6. **Product owner feedback:** Docs slice for #507 is ready for operators: clear human-only checklist and a safe dry-run helper that refuses wrong hosts and short keys. GSC/Bing/Brave account verification remains human-only as intended; agents must not mark those complete without operator confirmation on the issue.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
8. **Relevant log excerpts:**
   - IndexNow dry-run: `DRY_RUN=1 - payload only, no POST` with `urlList` length 2 and redacted key.
   - pos-haproxy: `GET /` and assets 200 during landing smoke (~15:03:40Z).
   - pos-front: no new compile errors in window; prior bundle generation OK at 14:56Z.
