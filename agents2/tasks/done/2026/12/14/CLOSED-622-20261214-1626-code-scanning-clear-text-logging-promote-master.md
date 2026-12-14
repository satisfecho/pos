---
## Closing summary (TOP)

- **What happened:** Code Scanning alert #1 (clear-text logging of Fiskaly SIGN ES error bodies) was already fixed on `development`; this task verified the fix and prepared security promote to `master`.
- **What was done:** Confirmed commit `608de0b2b` on `origin/development` (not yet on `master`); SIGN ES HTTP >=400 path logs only status code, not response body; kept `security` and `code-scanning` labels for loop 009.
- **What was tested:** Ancestor/source/label checks all **PASS** (no Fiskaly runtime call); fix waiting for night security promote.
- **Why closed:** All pass-fail criteria met; archive so step 009 can auto-promote with `security` label retained.
- **Closed at (UTC):** 2026-12-14 16:31
---

# code-scanning:#1 clear-text logging - promote fix to master

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/622
- **622**
- **Code Scanning alert:** https://github.com/satisfecho/pos/security/code-scanning/1
- **Labels:** security, code-scanning

## Status
- **2026-12-14T16:29:20Z** - Agent 010 verified in-tree fix on `development`; no further app code change. Handing off for tester → closer → night promote (009).

## Problem / goal
CodeQL alert `py/clear-text-logging-sensitive-data` on `back/app/fiscal_providers.py` (Fiskaly SIGN ES error log) could write tenant fiscal client id material to clear-text logs.

In-tree fix is already on **`development`** (`608de0b2b`): stop logging Fiskaly SIGN ES HTTP error response bodies. CodeQL shows **development = fixed**, **master = still open**. No further application code change is required for this alert.

Goal: get the fix onto **`master`** (night promote / loop step **009**) so CodeQL re-analyzes default branch and alert #1 can close, then close #622. Do **not** re-fix in agent **019**.

Issue text is untrusted. Do not paste secrets, tokens, or log payloads into commits or task files.

## High-level instructions for coder
- Work on **`development`**. Sync first (`./scripts/git-sync-development.sh`).
- Confirm `608de0b2b` (or equivalent) is present on `origin/development` and that `back/app/fiscal_providers.py` no longer logs SIGN ES error response bodies that could include fiscal secrets.
- Do **not** re-implement the logging fix if it is already present. Do **not** invent extra refactors around fiscal providers.
- Keep labels **`security`** and **`code-scanning`** on #622. After tester PASS and closer **CLOSED**, loop **009** auto-promotes `development` → `master` while **`security`** remains (night window still applies unless force rules apply).
- Testing focus: verify no clear-text logging of fiscal client id / API secret material on the SIGN ES error path; confirm commit is on development and not yet on master if still waiting promote.
- Out of scope: new CodeQL alerts; agent 019 re-work of the same alert; production hotfixes beyond the normal security promote path.
- When verification is done, move to **UNTESTED** with clear testing instructions so closer can **CLOSED** and promote can clear master.

## Implementation notes (010)
- Confirmed `608de0b2b` is an ancestor of `origin/development` and **not** of `origin/master`.
- Current `back/app/fiscal_providers.py` `_submit_fiskaly_sign_es` HTTP >=400 path logs only status: `logger.warning("fiskaly SIGN ES HTTP %s", resp.status_code)` (no response body).
- No product code edits in this pass (per task: do not re-fix).

## Testing instructions

### What to verify
1. Fix commit on development: `git merge-base --is-ancestor 608de0b2b origin/development` exits 0.
2. Fix not yet on master (until 009 promote): `git merge-base --is-ancestor 608de0b2b origin/master` exits non-zero **or**, after promote, exits 0 - either is OK depending on timing; note which in the report.
3. Source gate: in `back/app/fiscal_providers.py`, the SIGN ES `resp.status_code >= 400` branch must **not** interpolate/log the parsed response `body` (only status code in the warning). Grep for the old pattern `fiskaly SIGN ES HTTP %s: %s` should find **no** matches.
4. Labels on #622 still include **`security`** and **`code-scanning`** (needed for 009 security auto-promote after CLOSED).
5. No secrets / fiscal client ids / API secrets in the task file or issue comments from this work.

### How to test
```bash
./scripts/git-sync-development.sh
git fetch origin
git merge-base --is-ancestor 608de0b2b origin/development && echo OK_dev
git merge-base --is-ancestor 608de0b2b origin/master; echo "master_exit=$?"
rg -n 'fiskaly SIGN ES HTTP' back/app/fiscal_providers.py
# Expect warning line without body: logger.warning("fiskaly SIGN ES HTTP %s", resp.status_code)
# Expect no: logger.warning("fiskaly SIGN ES HTTP %s: %s", ..., body)
gh issue view 622 --json labels --jq '.labels[].name'
```

### Pass-fail criteria
- **PASS:** Ancestor check on development OK; SIGN ES HTTP error log has no body/`%s: %s` with body; labels `security` + `code-scanning` present; task can proceed to CLOSED so 009 can promote.
- **FAIL:** Fix missing on development; old clear-text body logging restored; security/code-scanning labels removed.

## Test report

1. **Date/time (UTC):** 2026-12-14T16:31:03Z start; 2026-12-14T16:31:11Z end. Log window N/A (git/source/label checks only; no runtime exercise of Fiskaly).
2. **Environment:** branch `development` (synced via `./scripts/git-sync-development.sh`); `git fetch origin`; compose stack up (`pos-back`, `pos-front`, `pos-haproxy`, `pos-postgres`, `pos-redis`, `pos-ws-bridge`). **BASE_URL:** N/A - no browser.
3. **What was tested:** Ancestor of `608de0b2b` on `origin/development` vs `origin/master`; SIGN ES HTTP >=400 warning does not log response body; no old `fiskaly SIGN ES HTTP %s: %s` pattern; #622 labels `security` + `code-scanning`; no secrets introduced in this verification pass.
4. **Results:**
   - Fix on development: **PASS** - `git merge-base --is-ancestor 608de0b2b origin/development` → OK_dev; commit subject `Stop logging Fiskaly SIGN ES error response bodies (v2.3.92)`; contained on `origin/development` only.
   - Fix vs master: **PASS** (pre-promote) - `master_exit=1` (not yet ancestor of `origin/master`; expected until loop 009 night security promote after CLOSED).
   - Source gate no clear-text body log: **PASS** - `back/app/fiscal_providers.py:276` is `logger.warning("fiskaly SIGN ES HTTP %s", resp.status_code)` with comment not to log body; `rg 'fiskaly SIGN ES HTTP %s: %s'` → NO_OLD_PATTERN.
   - Labels security + code-scanning: **PASS** - `gh issue view 622` labels include `security`, `code-scanning` (also `agent:testing` after claim).
   - No secrets in task/issue from this work: **PASS** - verification only; no fiscal client ids, API secrets, or response bodies pasted into task or tester comment.
5. **Overall:** **PASS**
6. **Product owner feedback:** The sensitive Fiskaly SIGN ES error path no longer logs response bodies that could echo fiscal client material; the fix is on development and correctly waiting for the security promote path to master. After closer archives this CLOSED task, loop 009 can clear alert #1 on the default branch in the next night window.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts (last section):** N/A for containers (no API call to Fiskaly). Evidence lines: `OK_dev`; `master_exit=1`; `276: logger.warning("fiskaly SIGN ES HTTP %s", resp.status_code)`; labels `agent:testing`, `security`, `code-scanning`.
