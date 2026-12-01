# Secret leak: `config.env.bak` in autoshelve commit

Date: 2026-11-30

## What happened

Commit [`4ef06f3ce`](https://github.com/satisfecho/pos/commit/4ef06f3ce4478559e39e124aa7236369fb63c9a6) (`Autoshelve agent-host dirty tree…`) added **`config.env.bak-smtp-20261130`** with live SMTP / related secrets. GitGuardian flagged it.

That commit is **not** on current `development` or `master` tips. The temporary `wip/agent-host-autoshelve-20261130T1817Z` branch ref is gone, but GitHub still serves the blob by **commit SHA** (orphaned object).

## Do not follow this GitGuardian suggestion

```text
git add config.env.bak-smtp-20261130
git commit --amend
git push --all --force
git push --tags --force
```

That **re-stages the secret** and force-pushes. It does **not** scrub history. Ignore it for this case.

## Correct response (already partly done)

1. **Rotate** every secret that was in that bak file (SMTP, Gmail App Password, Revolut sandbox, demo passwords, etc.). Done on 2026-11-30.
2. Confirm **no branch / tag / open PR** still contains the path (scan: `git ls-remote` + `git cat-file -e <sha>:config.env.bak-smtp-20261130`). As of 2026-11-30 evening: **0 hits**.
3. **Ignore / revoke** in GitGuardian after rotation.
4. Ask **GitHub Support** to purge unreachable commit `4ef06f3ce4478559e39e124aa7236369fb63c9a6` (or wait for GC; SHA URLs can linger).
5. Do **not** force-push `master` / `development` just for this orphaned commit.

## Guards added after the leak

- `.gitignore`: `config.env.bak`, `config.env.bak-*`, …
- `scripts/git-sync-development.sh` autoshelve: unstage / refuse secret env paths before commit
- `scripts/git-hooks/pre-commit`: blocks `config.env.bak*` basenames
- Commit `524451374` documented the autoshelve ignore fix
