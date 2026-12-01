# Agent loop blocked: git sync conflict on agent host

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/487
- **487**

## Status
- **Waiting for human** - hard gate: amvara9 host recovery (`/development/pos`). Agent 010 on amvara3 cannot SSH to production; local sync is healthy (`git_sync_block=no`).
- **Waiting notice posted:** 2026-12-01T05:18:13Z

## Problem / goal
Watchdog opened #487 (`agent-loop-blocker: git-sync`). The agent host worktree cannot sync `development` (`unmerged-before-pull`). Stamp path cited in the issue: `tmp/agent-git-sync-blocked.txt` under the agent host repo. While the stamp is active, steps that require git sync skip work (including GitHub → FEAT intake on that host).

This is primarily **host recovery**, not a product feature. Code/docs already cover prevention (`scripts/git-sync-development.sh`, CHANGELOG auto-union, autoshelve, watchdog). Goal: clear the block, restore sync, and only harden scripts/docs if a **new** conflict class appears.

Docs: `docs/agent-loop.md` (Git sync stuck), `docs/pos-dev-amvara3.md` (prior CHANGELOG UU recoveries).

## High-level instructions for coder
- **Stay parked** until a human with amvara9 SSH confirms recovery on #487 (stamp cleared, `./scripts/git-sync-development.sh` exit 0). Do not rename to WIP from amvara3 without that access.
- Work on the **agent host** repo that owns the stamp (issue host path `/development/pos`). Run `git status` and identify unmerged paths; do **not** paste secrets, tokens, or `.env` into the issue or task file.
- Resolve unmerged files safely (common case: `CHANGELOG.md` UU - keep both Unreleased bullets when both are valid; see prior recoveries in `docs/pos-dev-amvara3.md`). Drop or apply conflicted stashes only when understood.
- Re-run `./scripts/git-sync-development.sh` until exit 0; confirm `tmp/agent-git-sync-blocked.txt` is gone and `./scripts/watchdog-pos-cursor-loop.sh --status` (or equivalent) no longer reports a git-sync block.
- If the conflict class is already covered by CHANGELOG auto-union / stamp discard / autoshelve, **do not** invent new features - recover and close.
- Only if a **recurring new** unmerged path class appears: extend allowlist / merge helper / docs with a minimal change; keep behavior configurable via existing `AGENT_GIT_SYNC_*` env knobs.
- Prefer **`development`**. After tester PASS and closer CLOSED, promote follows normal cadence (not security-urgent unless labeled).
- When recovered: comment on #487 with recovery summary (no secrets) so the issue can close.
