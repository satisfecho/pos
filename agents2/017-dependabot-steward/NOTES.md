# 017 Dependabot steward - notes

Silent background agent. **Does not open GitHub issues.**

## Goal

Keep the Dependabot PR queue **empty**. Routine product work does **not** use PRs (agents push `development`). Dependabot PRs are the exception and must be drained.

## Lessons (2026-12-14) - keep in the loop

| Lesson | What to do next time |
|--------|----------------------|
| Safe greens merge one per cycle | Local steward squash-merges **1** patch/minor with green CI (`AGENT_017_AUTO_MERGE=1`) |
| Single-package Angular/peer bumps break `npm ci` | **Never** merge lone `@angular/*` bumps. Coordinated exact pin of the whole peer set on `development`, then **close** superseded PRs |
| Actions majors are fine as a batch | Bump checkout/setup-*/codeql together on `development`; close single-action PRs |
| Runtime majors need a plan | Node Docker, Python Docker, AG Grid major: coordinated upgrade + smoke; then close PR. Do **not** leave them open forever |
| Exact pins / supply chain | `package.json` exact only; lock `resolved`+`integrity`; `python3 scripts/check-npm-exact-pins.py`; prefer **fewer** deps; no version guessing |
| Author filter | Dependabot only; ignore human PRs |
| Cap | Local: 1 merge/cycle. Cursor: fix stuck conflicts / red CI / stuck majors (max 3 PRs touched) |
| Stuck majors wake cursor | When open PRs remain and **no** safe merge candidate, preflight sets daily `needs_cursor` (`AGENT_017_CURSOR_ON_STUCK=1`, default). Interval uses last **CURSOR** stamp only - LOCAL steward lines must not reset it |
| Remaining queue (2026-12-16) | Open Dependabot majors: Node 26, AG Grid 37, puppeteer 26, jasmine 7, @types/node 26, ngx-translate 18. **Python 3.15 (#636) landed on `development`** and the Dependabot PR was closed. Auto-merge will **not** clear the rest; need coordinated exact-pin upgrades then close PRs |
| Lone peer majors stay red | `#638` http-loader 18 needs core >=18; `#617` community 37 needs matching `ag-grid-angular`. Comment human-review; do **not** rebase-spam or merge. Land matched pins on `development`, then close |
| Promote stamps | 017 `last-scan.json` / `last-actions.json` are promote allowlisted so step **009** is not blocked by steward dirt (bug found 2026-12-15) |

## How other projects work with Dependabot

1. **Dependabot auto-rebase (default):** When `development` moves, Dependabot rebases its own PRs. After ~30 days without merge it stops. Comment `@dependabot rebase` to nudge sooner.
2. **Do not push casual commits** onto Dependabot branches. Extra commits stop auto-rebase unless the commit message includes `[dependabot skip]` / `[skip dependabot]`.
3. **GitHub Actions automerge:** Optional for patch only. We use local steward merge instead.
4. **Conflict recovery:** Prefer `@dependabot rebase` / `recreate`. Manual lockfile regen only when Dependabot cannot finish.
5. **Supersede pattern:** Land the real upgrade on `development` yourself → `gh pr close <n> --comment "Superseded by …"`.

## POS design

| Layer | Role |
|-------|------|
| Preflight `scripts/dependabot-steward-preflight.sh` | List open Dependabot PRs; classify merge candidates vs blocked majors |
| Local `scripts/dependabot-steward.sh` | Rebase comments + **one** safe squash-merge per cycle |
| Cursor agent `017-dependabot-steward.md` | Stuck conflicts / red CI lockfile fixes only; no issues; no blind majors |

## Commands cheat sheet

- `@dependabot rebase`
- `@dependabot recreate`
- `@dependabot squash and merge`
- `@dependabot merge`
- `@dependabot close`

## Safety

- Author filter: Dependabot only
- No GitHub issues from this agent
- No blind major merges from the steward (Node / Python / AG Grid / Docker / Actions major lines stay **blocked** for auto-merge)
- Majors still must be **cleared** by a coordinated exact-pin upgrade on `development` (not abandoned)

## One merge per loop

1. `@dependabot rebase` on conflicted PRs (cooldown).
2. Squash-merge **at most one** PR where: author Dependabot, `MERGEABLE`, CI green, bump kind **patch** / **minor** / safe **unknown** floor, not blocked major.

Disable merge only: **`AGENT_017_AUTO_MERGE=0`**. Dry run: **`AGENT_017_DRY_RUN=1`**.

## npm / Angular pins (mandatory)

Exact versions in `package.json`; matching `package-lock.json` with integrity. No guessing. Prefer removing deps. Run **`python3 scripts/check-npm-exact-pins.py`**. Rule: **`.cursor/rules/npm-exact-pins-supply-chain.mdc`**.

## Related

- Code Scanning drain: agent **019** (separate queue)
- Promote to master: step **009** (night window)
