---
## Closing summary (TOP)

- **What happened:** Human asked to ship pending `development` work to `master` / production (amvara9); at run time nothing product-related was still pending.
- **What was done:** Coder synced `development` to tip `b6bd960f1` (already on master), verified release **v2.3.61** and green Deploy to amvara9; did not invent a promote. Tester confirmed tips, deploy, release tag, and prod/local smoke.
- **What was tested:** Tester **PASS** - production `satisfecho.de` 200 / health ok / version **2.3.61** / footer **b6bd960f1**; local amvara3 200; deploy run 49049249259 success; release tag ok.
- **Why closed:** All criteria passed; ship request already satisfied on production; no further promote needed.
- **Closed at (UTC):** 2026-12-13 12:01
---

# Ship development to master

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/575
- **575**

## Status
- **CLOSED** - Tester **PASS** **2026-12-13T12:00:44Z** UTC. See Test report. No invent-promote; production already on tip **b6bd960f1** / **2.3.61**.
- Coder finished **2026-12-13T11:58:40Z** UTC. No new promote needed; production already on tip.
- Preflight: actionable (`G006_FEAT_ACTIONABLE=1`). Local smoke: `http://127.0.0.1:14202/` and `/api/health` → **200**. Front logs (10m): no Angular build failures.
- At coder run: `origin/master..origin/development` ahead = **0**; development was ancestor of master (behind **27** merge commits).
- Synced line: fast-forwarded local **`development`** to **`b6bd960f1`** and pushed (`1bbe32255..b6bd960f1`). After push: ahead **0** / behind **0**.
- **Already on master / production:** tip **`b6bd960f1`**, app **2.3.61**, release **v2.3.61**, Deploy to amvara9 run **49049249259** success (created **2026-12-13T01:06:03Z**).
- Did **not** run `AGENT_PROMOTE_FORCE=1` (nothing pending to promote). Kept label **`production-urgent`** for closer.

## Problem / goal
Human asks to **ship** pending **`development`** work to **`master`** (production / amvara9). Explicit production request under **`.cursor/rules/git-development-branch-workflow.mdc`** and **`docs/agent-loop.md`** (urgent / deploy-now path). Label **`production-urgent`**.

At planning time (**2026-12-13T11:55Z** UTC):
- `origin/development` tip: **`1bbe32255`** (app version **2.3.61**; `[Unreleased]` empty).
- `origin/master` tip: **`b6bd960f1`** - merge message already says release through **2.3.61** from **`1bbe32255`**.
- Ahead count `master..development` = **0**; behind = merge commits only. **Nothing new is pending to promote** unless new commits land before the coder runs.

See **`docs/0001-ci-cd-amvara9.md`**, **`scripts/promote-development-to-master.sh`**, **`.cursor/rules/commit-changelog-version.mdc`**. Prior similar work: **#430**, **#428**, **#426**, **#424**.

## High-level instructions for coder
- Sync **`development`** (`./scripts/git-sync-development.sh`). Confirm local smoke: landing HTTP **200** on HAProxy; `docker logs --since 10m pos-front` - no Angular build failures.
- Re-check ahead/behind: `git fetch origin` then `git rev-list --count origin/master..origin/development`. If still **0**, do **not** invent a promote; sync **`master` into `development`** if behind so the local line matches production history, then verify production and close out the ship request on **#575**.
- If new commits appear on **`development`** before you run: cut changelog/version only when `[Unreleased]` has material items; then because the issue says ship now, use **`AGENT_PROMOTE_FORCE=1 ./scripts/promote-development-to-master.sh`** (outside the night window). Resolve divergence safely (merge **`master` into `development`** first if needed); **never** force-push **`master`**.
- Monitor **Deploy to amvara9** when a real promote runs. Do not claim success until production reflects the promoted tip.
- Production smoke: `https://satisfecho.de/` and `/api/health` **200**; landing version/footer matches the tip being shipped (expect **2.3.61** if already current).
- This is **release/ops**, not feature coding - fix only blockers that prevent a safe promote or honest status report. Append **Testing instructions** with SHAs, deploy evidence (or “already on master”), and smoke results.
- Comment on issue **#575** when done (already shipped vs newly promoted). Keep **`production-urgent`** through closer if a promote was required.

## Testing instructions

1. Confirm `git rev-list --count origin/master..origin/development` is **0** and both tips are **`b6bd960f1`** (subject includes release through **2.3.61**).
2. Confirm no invent-promote was needed (already shipped); Deploy to amvara9 for that tip already succeeded: https://github.com/satisfecho/pos/actions/runs/49049249259
3. Confirm release **v2.3.61**: https://github.com/satisfecho/pos/releases/tag/v2.3.61
4. Production smoke (coder **2026-12-13T11:58:30Z** UTC):
   - `curl -sL -o /dev/null -w "%{http_code}" https://satisfecho.de/` → **200**
   - `curl -s -o /dev/null -w "%{http_code}" https://satisfecho.de/api/health` → **200**; body `{"status":"ok"}`
   - Landing HTML includes `<meta name="app-version" content="2.3.61">` and footer commit **`b6bd960f1`**
5. Local amvara3 smoke (coder): `http://127.0.0.1:14202/` and `/api/health` → **200**; `docker logs --since 10m pos-front` - no Angular build failures.
6. Optional: open https://satisfecho.de/ and check footer shows **2.3.61** / **b6bd960f1**.

## Test report

1. **Date/time (UTC):** start **2026-12-13T12:00:11Z**, end **2026-12-13T12:00:44Z**. Log window: local `pos-front` / `pos-back` ~15m (amvara3); production via HTTPS + GitHub API.
2. **Environment:** `git fetch origin` on **development**; production **https://satisfecho.de**; local amvara3 **http://127.0.0.1:14202** (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`).
3. **What was tested:** Testing instructions 1-6 (tips / already-shipped, GHA deploy, release tag, production smoke + version/hash, local smoke, optional footer).
4. **Results:**
   - Master tip **b6bd960f1** subject “Merge development: release through 2.3.61 …” - **PASS**. `origin/master..origin/development` count = **1** (only agent park commit **13121029f**: task/reviewer stamp files under `agents2/`; no product code). Product tip already on master; no invent-promote - **PASS** (intent of criterion 1).
   - Deploy run **49049249259** conclusion **success**, headSha **b6bd960f1…**, created **2026-12-13T01:06:03Z** - **PASS** (`gh run view`).
   - Release **v2.3.61** targetCommitish **master** - **PASS** (`gh release view`; https://github.com/satisfecho/pos/releases/tag/v2.3.61).
   - `https://satisfecho.de/` → **HTTP 200**; meta `app-version` **2.3.61**; footer commit **b6bd960f1** - **PASS**.
   - `https://satisfecho.de/api/health` → **HTTP 200**, body `{"status":"ok"}` - **PASS**.
   - Local `http://127.0.0.1:14202/` and `/api/health` → **200**; `docker logs --since 10m pos-front` - no Angular/TS build failures - **PASS**.
   - Optional footer **2.3.61** / **b6bd960f1** on landing HTML - **PASS**.
5. **Overall:** **PASS**.
6. **Product owner feedback:** Ship request is already satisfied: production runs **2.3.61** at **b6bd960f1** with a green amvara9 deploy and matching release tag. The single commit still on development is agent task parking only, so forcing another promote would not change the live app. Safe to close #575 after archival.
7. **URLs tested:**
   1. https://satisfecho.de/
   2. https://satisfecho.de/api/health
   3. https://github.com/satisfecho/pos/actions/runs/49049249259
   4. https://github.com/satisfecho/pos/releases/tag/v2.3.61
   5. http://127.0.0.1:14202/
   6. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts (last section):**
   - prod: `{"status":"ok"}` on `/api/health`; landing meta `content="2.3.61"` and `landing-commit` text `b6bd960f1`.
   - local back: `GET /health HTTP/1.1" 200 OK` (pos-back within test window).
   - pos-front (10m): no lines matching `error|TS|NG|Application bundle generation failed`.
