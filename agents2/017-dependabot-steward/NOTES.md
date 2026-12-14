# 017 Dependabot steward - notes

Silent background agent. **Does not open GitHub issues.**

## How other projects work with Dependabot

1. **Dependabot auto-rebase (default):** When `development` moves, Dependabot rebases its own PRs. After ~30 days without merge it stops. Comment `@dependabot rebase` to nudge sooner.
2. **Do not push casual commits** onto Dependabot branches. Extra commits stop auto-rebase unless the commit message includes `[dependabot skip]` / `[skip dependabot]`.
3. **GitHub Actions automerge:** Common pattern: on `pull_request` where `actor == dependabot[bot]`, use `dependabot/fetch-metadata`, then `gh pr merge --auto` for **patch** (sometimes minor) only. Majors stay manual.
4. **Conflict recovery:** Prefer `@dependabot rebase` / `recreate`. Manual lockfile regen only when Dependabot cannot finish.
5. **Agentic helpers:** GitHub documents Actions + optional agentic workflows for summaries; **merge gating stays in deterministic CI**, not in the LLM.

## POS design

| Layer | Role |
|-------|------|
| Preflight `scripts/dependabot-steward-preflight.sh` | List open Dependabot PRs; set `G017_NEEDS_REBASE` / `G017_NEEDS_CURSOR` |
| Local `scripts/dependabot-steward.sh` | Post `@dependabot rebase` with cooldown (no cursor) |
| Cursor agent `017-dependabot-steward.md` | Only when still conflicted after cooldown or CI red; no issues |

## Commands cheat sheet

- `@dependabot rebase`
- `@dependabot recreate`
- `@dependabot squash and merge`
- `@dependabot merge`
- `@dependabot close`

## Safety

- Author filter: Dependabot only
- No GitHub issues from this agent
- No blind major merges (Node / Python / Angular / AG Grid majors)
