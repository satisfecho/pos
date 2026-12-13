# Review autoshelve branches

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/576
- **576**

## Status
Implemented 2026-12-13. Both leftover shelves were superseded by `development`; deleted via existing prune script with `AGENT_AUTOSHELVE_KEEP=0`. Default keep-2 rolling backup unchanged.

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

## Testing instructions

1. From repo root: `git fetch origin --prune`.
2. Confirm no leftover shelves: `git branch -r --list 'origin/wip/agent-host-autoshelve-*'` prints nothing.
3. Confirm protected remotes still exist: `git rev-parse origin/development origin/master` succeeds. `origin/gilberto-dev` is out of scope (do not delete).
4. Dry-run default policy (keep 2) with zero remotes: `AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh` exits 0 with `no matching remote branches` (or keep=0 if none).
5. Confirm KEEP=0 is documented: `scripts/prune-agent-host-autoshelve-branches.sh` header mentions `AGENT_AUTOSHELVE_KEEP=0`; `docs/agent-loop.md` states keep-2 is not a merge check and KEEP=0 is for post-review delete.
6. Do **not** recreate the deleted 2026-12-05 shelves. If a new autoshelve appears later, it is a new backup, not a restore of these two.
