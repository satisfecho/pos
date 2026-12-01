# Agent loop blocked: git sync conflict on agent host

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/487
- **487**

## Status
- **CLOSED** - recovered on amvara9; stamp cleared; watchdog `git_sync_block=no`.

## Closing summary
Watchdog stamp at `/development/pos/tmp/agent-git-sync-blocked.txt` was stale (`unmerged-before-pull` on `config.env.example`, `docs/0093-livekit-reservation-agents.md`, `docs/README.md`). amvara3 stayed healthy; Agent 010 had parked waiting for human because that host has no SSH to amvara9.

Recovery (operator laptop with `ssh amvara9`): discarded stamp-only dirt, ran `./scripts/git-sync-development.sh` (fast-forwarded local `development` 124 commits), cleared the stamp, returned the production checkout to `origin/master`. Containers stayed up.

Hardening shipped: `scripts/recover-agent-git-sync-block.sh` (local + `AGENT_GIT_SYNC_REMOTE_HOST`), watchdog auto-recover before GitHub escalate, docs/`010` guidance so host-path `/development/pos` is recovered via SSH instead of indefinite FEAT parking.

## Problem / goal
Clear agent-host git-sync block so intake and coding steps can run again.

## High-level instructions for coder
Done - see Closing summary.
