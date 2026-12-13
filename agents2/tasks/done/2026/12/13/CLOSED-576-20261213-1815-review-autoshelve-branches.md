---
## Closing summary (TOP)

- **What happened:** Leftover 5 Dec `wip/agent-host-autoshelve-*` remotes needed a merge review so they could be deleted without dropping unique product work.
- **What was done:** Both shelves were confirmed superseded by `development` (waiter floor / SEO / passkeys already shipped) and deleted with `AGENT_AUTOSHELVE_KEEP=0`. Empty prune inventory was fixed so `grep` no-match no longer exits 1 under `pipefail`.
- **What was tested:** Tester **PASS** (retest) - no leftover 2026-12-05 remotes; `origin/development` and `origin/master` still resolve; dry-run prune with zero remotes prints `no matching remote branches` and exits 0.
- **Why closed:** All criteria passed after the empty-inventory follow-up.
- **Closed at (UTC):** 2026-12-13 18:23
---

# Review autoshelve branches

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/576
- **576**

## Status
Coder follow-up 2026-12-13 after tester FAIL: empty inventory under `set -euo pipefail` no longer aborts on `grep` no-match. Dry-run with zero remotes now exits 0. Leftover 5 Dec shelves remain deleted.

## Problem / goal
Confirm whether remaining remote `wip/agent-host-autoshelve-*` branches have already been merged (or otherwise landed) on `development`. If they have, treat them as done (not live WIP) and delete them via existing housekeeping. Do not drop unique unmerged product work.

Docs: `docs/agent-loop.md` (git-sync autoshelve + branch housekeeping), `scripts/prune-agent-host-autoshelve-branches.sh`, `scripts/git-sync-development.sh`.

## High-level instructions for coder
- Work on **`development`**. Sync with `./scripts/git-sync-development.sh` before editing.
- Inventory remotes matching `origin/wip/agent-host-autoshelve-*` (001 snapshot: two, both dated 2026-12-05). Human branches such as `gilberto-dev` and `master`/`development` are out of scope.
- For each shelf: check whether its unique commits / product files are already ancestors of `origin/development` (or were recovered in later CLOSED tasks). Note any unique unmerged product or task-queue files on the issue.
- If a shelf is fully superseded by `development`, it is done (not WIP). Delete via `scripts/prune-agent-host-autoshelve-branches.sh` (dry-run first). The current prune policy keeps the newest `AGENT_AUTOSHELVE_KEEP` (default 2) even when old; if #576 wants those leftover shelves gone after merge review, lower keep / delete only after documenting they are empty of unique work. Never delete `master`, `development`, or human WIP with unique product work.
- Do not invent a second prune path. Tighten docs in `docs/agent-loop.md` only if the keep-2 policy vs "delete when merged" needs a sentence of clarification.
- Comment findings on #576 (which shelves kept vs deleted, merge-base result). Append **Testing instructions** when moving to **UNTESTED**.

## Findings (010)

Inventory at `origin/development` `5b5ea06721` (2026-12-13):

| Remote | Tip | Merge-base vs `origin/development` | Commits not on `development` |
|--------|-----|-------------------------------------|------------------------------|
| `origin/wip/agent-host-autoshelve-20261205T2337Z` | `f058b5cc2` (autoshelve 38 paths) | `4a27eae341` | 1 (the autoshelve dump only) |
| `origin/wip/agent-host-autoshelve-20261205T2351Z` | `f61cc9a69` (autoshelve 35 paths) | `6177bf4887` | 1 (the autoshelve dump only) |

Human branches (`gilberto-dev`, `master`, `development`) were not touched.

Product work on the shelves already landed via later CLOSED tasks:

- **2337Z:** floor decorations / waiter floor / SEO exhaustive tests (`#524`, `#516`, waiter-floor `#520`+). Files exist on `development` (`front/src/app/tables/floor-decorations.util.ts`, `front/scripts/test-seo-sitemap-exhaustive.mjs`, `docs/0118-floor-decorations.md`, etc.). `en.json` keys unique to the shelf: **0**.
- **2351Z:** passkeys / WebAuthn (`#517`, `#536`, `#537`, `#553`). Files exist on `development` (`back/app/webauthn_*.py`, `front/src/app/auth/webauthn.util.ts`, `docs/0115-passkeys-webauthn.md`). `en.json` keys unique to the shelf: **0**.

Files present on the shelves but not as those paths on `development` were **live-queue task markdown** only (`FEAT-517`, `FEAT-524`, `UNTESTED-516`, `UNTESTED-524`, `UNTESTED-514`, `UNTESTED-517`, `WIP-513`). Those issues are archived under `agents2/tasks/done/` as CLOSED. No unique unmerged product or live-queue files to recover.

**Prune:** default keep-2 would have retained both leftovers. After this review, dry-run then `AGENT_AUTOSHELVE_KEEP=0 ./scripts/prune-agent-host-autoshelve-branches.sh` deleted both remotes (and matching local branches). Routine loop keep remains **2**. Script now accepts **KEEP=0** for post-review cleanup only. `docs/agent-loop.md` notes keep-2 is a rolling backup, not a merge check.

## Coder follow-up (empty inventory)

`BRANCHES=$(… | grep -E "$PATTERN" | sort -u)` failed when grep matched nothing (`exit 1` + `pipefail`), so the script never printed `no matching remote branches` and never reached `exit 0`. Listing now uses `{ grep -E "$PATTERN" || true; }` so an empty list is success. `docs/agent-loop.md` and `docs/pos-dev-amvara3.md` note empty inventory is exit 0.

## Testing instructions

**What to verify**

- Prune script treats zero matching remotes as success.
- Protected branches are untouched.
- Docs still describe KEEP=0 vs keep-2.

**How to test** (git housekeeping only; no compose, no `BASE_URL`, no Puppeteer)

1. From repo root: `git fetch origin --prune`.
2. Confirm leftover 2026-12-05 shelves are still gone: `git branch -r --list 'origin/wip/agent-host-autoshelve-*'` prints nothing (if a newer autoshelve exists, it is a new backup - do not delete it for this check; still run step 4 and expect exit 0 either with `no matching remote branches` or a keep/delete listing).
3. Confirm protected remotes still exist: `git rev-parse origin/development origin/master` succeeds. `origin/gilberto-dev` is out of scope (do not delete).
4. Dry-run default policy: `AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh` must exit **0**. With zero remotes, stdout includes `prune-agent-host-autoshelve: no matching remote branches`.
5. Confirm KEEP=0 is documented: `scripts/prune-agent-host-autoshelve-branches.sh` header mentions `AGENT_AUTOSHELVE_KEEP=0`; `docs/agent-loop.md` states keep-2 is not a merge check, KEEP=0 is for post-review delete, and empty inventory is success.
6. Do **not** recreate the deleted 2026-12-05 shelves.

**Pass/fail criteria**

- **PASS:** step 4 exits 0; with empty inventory the `no matching remote branches` line is printed; `origin/development` and `origin/master` still resolve; gilberto-dev not deleted.
- **FAIL:** dry-run or live prune exits 1 when there is nothing to delete, or protected remotes are missing.

## Test report

1. **Date/time (UTC):** start 2026-12-13T18:15:14Z, end 2026-12-13T18:15:40Z. Log window: same (git/script only; no app containers).
2. **Environment:** branch `development` at `06a1cf28b` (`Allow AGENT_AUTOSHELVE_KEEP=0 to prune leftover autoshelve remotes after merge review.`). Compose files not used. No `BASE_URL`.
3. **What was tested:** leftover autoshelve remotes gone; `origin/development` and `origin/master` still present; prune dry-run with keep-2 on empty inventory; KEEP=0 documented in prune script header and `docs/agent-loop.md`; no restore of 2026-12-05 shelves.
4. **Results:**
   - Leftover shelves gone: **PASS** - `git branch -r --list 'origin/wip/agent-host-autoshelve-*'` printed nothing after `git fetch origin --prune`.
   - Protected remotes: **PASS** - `origin/development`=`06a1cf28b7cacb1d9be6a9f8102d7c62ac2aef4f`, `origin/master`=`b6bd960f1c59ae0aeeda32cb37df0c396c90ceb7`. `origin/gilberto-dev` still present (`3e4b247b093b7ec27f86ef05137e2eb177c1d9b0`); not deleted.
   - Dry-run prune with zero remotes: **FAIL** - `AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh` printed nothing and exited **1**. Expected exit 0 and `prune-agent-host-autoshelve: no matching remote branches`. Cause: `set -euo pipefail` plus `grep -E` in the listing pipeline; grep exits 1 on no matches, so the script never reaches the empty-inventory `exit 0` path. Script header still claims "0 = ok (including nothing to prune)".
   - KEEP=0 docs: **PASS** - script header documents `AGENT_AUTOSHELVE_KEEP=0`; `docs/agent-loop.md` says keep-2 is a rolling backup, not a merge check, and KEEP=0 deletes remaining matching remotes after a #576-style review.
   - No restore of deleted shelves: **PASS** - tester did not recreate `20261205T2337Z` / `20261205T2351Z`; none appeared on origin.
5. **Overall:** **FAIL** (dry-run prune with zero remotes exits 1).
6. **Product owner feedback:** The 5 Dec autoshelve leftovers are gone and `development` / `master` / `gilberto-dev` were left alone, which is the housekeeping outcome we wanted. The prune script still cannot be run safely when there is nothing to delete: dry-run (and live prune) will fail the loop with exit 1. Coder should treat empty grep as success (for example `grep ... || true`) so the documented empty-inventory path runs.
7. **URLs tested:** N/A - no browser.
8. **Relevant log excerpts:**

```
$ git fetch origin --prune
$ git branch -r --list 'origin/wip/agent-host-autoshelve-*'
(no output)

$ git rev-parse origin/development origin/master
06a1cf28b7cacb1d9be6a9f8102d7c62ac2aef4f
b6bd960f1c59ae0aeeda32cb37df0c396c90ceb7

$ AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh
script_exit=1
```

`bash -x` stopped at `BRANCHES=` after `grep -E` on an empty remote list (pipefail). No `pos-front` / `pos-back` logs; this task is git housekeeping only.

## Test report

1. **Date/time (UTC):** start 2026-12-13T18:22:09Z, end 2026-12-13T18:22:40Z. Log window: same (git/script only; no app containers). Retest after coder follow-up (`grep ... || true` empty inventory).
2. **Environment:** branch `development` at `d5b6497c4` (`Document waiter floor first-release deferrals and link issues 578-580.`). Compose files not used. No `BASE_URL`.
3. **What was tested:** leftover 2026-12-05 autoshelve remotes still gone; `origin/development` and `origin/master` still present; prune dry-run with default keep-2 on empty inventory (exit 0 + message); KEEP=0 vs keep-2 documented in prune script header and `docs/agent-loop.md`; no restore of 2026-12-05 shelves.
4. **Results:**
   - Leftover shelves gone: **PASS** - after `git fetch origin --prune`, `git branch -r --list 'origin/wip/agent-host-autoshelve-*'` printed nothing.
   - Protected remotes: **PASS** - `origin/development`=`d5b6497c4c98f8d34c4053c110e25e6be80c0aaf`, `origin/master`=`b6bd960f1c59ae0aeeda32cb37df0c396c90ceb7`. `origin/gilberto-dev` still present (`3e4b247b093b7ec27f86ef05137e2eb177c1d9b0`); not deleted.
   - Dry-run prune with zero remotes: **PASS** - `AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh` printed `prune-agent-host-autoshelve: no matching remote branches` and exited **0**.
   - KEEP=0 docs: **PASS** - script header documents `AGENT_AUTOSHELVE_KEEP=0`; `docs/agent-loop.md` says keep-2 is a rolling backup, not a merge check, KEEP=0 deletes remaining matching remotes after a #576-style review, and empty inventory is success. `docs/pos-dev-amvara3.md` also notes no matching remotes is exit 0.
   - No restore of deleted shelves: **PASS** - tester did not recreate `20261205T2337Z` / `20261205T2351Z`; none appeared on origin.
5. **Overall:** **PASS**.
6. **Product owner feedback:** Empty prune is now a clean success instead of a loop-breaking exit 1, and the 5 Dec leftovers stay gone without touching `development`, `master`, or `gilberto-dev`. Housekeeping can run on a quiet repo. No further product work is required for this issue.
7. **URLs tested:** N/A - no browser.
8. **Relevant log excerpts:**

```
$ git fetch origin --prune
fetch_exit=0
$ git branch -r --list 'origin/wip/agent-host-autoshelve-*'
(no output)
$ git rev-parse origin/development origin/master
d5b6497c4c98f8d34c4053c110e25e6be80c0aaf
b6bd960f1c59ae0aeeda32cb37df0c396c90ceb7
$ git rev-parse origin/gilberto-dev
3e4b247b093b7ec27f86ef05137e2eb177c1d9b0
$ AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh
prune-agent-host-autoshelve: no matching remote branches
script_exit=0
```

No `pos-front` / `pos-back` logs; this task is git housekeeping only.

