# Agent loop - mac-stats-reviewer-style process for POS

This document defines a **multi-agent workflow** for this repository, modeled on the **mac-stats-reviewer** companion project (local reference: `~/projects/mac-stats-reviewer`). That project separates **coordination** (`mac-stats-reviewer`: tasks, prompts, optional autoresearch) from **implementation** (`mac-stats`). **POS is a single repo**: application code and agent coordination both live here; the split is **logical** (roles and folders), not two git roots.

**Sources in mac-stats-reviewer used as basis:** root `README.md` (agents overview, hourly commits - *not* adopted verbatim for POS), `agents/tasks/README.md` (task pipeline), and agent prompts under `agents/001-log-reviewer/` … `agents/007-committer/` (roles and handoffs). Optional **Track A autoresearch** (`agents/autoresearch/README.md`, `RUN_24H_*.md`) is **out of scope** for initial POS adoption unless you explicitly port tooling.

**POS active queue:** live task files and pipeline docs are under **`agents2/tasks/`** and **`agents2/TASKS-README.md`** (a symlink **`agents` → `agents2`** may exist for older paths; prefer **`agents2/`** in new work).

---

## Goals

- **Traceable work:** Each change flows through named stages (task file renames), like mac-stats-reviewer’s inbox pipeline.
- **Separation of concerns:** Review/analysis agents do not implement; coders implement; testers verify with evidence; closing reviewer archives; committer handles changelog/version only.
- **POS alignment:** Follow **`AGENTS.md`**, **`.cursor/rules/`** (catalog: **`docs/agent-cursor-rules.md`**), Docker-based backend tests, Puppeteer smokes (**`docs/testing.md`**), and **no new host installs** (see user/project rules).

## Decision plane ([Laya](https://github.com/NandhaKishorM/laya)-shaped)

We are integrating a **decision plane** into the thin loop: **tool coordinator** (next action / skip / escalate before a paid worker) and **answer quality gate** (keep / one repair / reopen after a result). Pattern write-up: [raro42/agents-explained](https://github.com/raro42/agents-explained).

Today this repo still uses **shell preflight** plus **Ollama / rules** for cheap triage. [Laya](https://github.com/NandhaKishorM/laya) clients are not required for every tick yet. Same roles; swap the decision head when ready.

---

## Git branching and production (essential)

This is **part of the agent strategy**, not optional tooling guidance.

| Branch | Role |
|--------|------|
| **`development`** | **Default for all routine work.** Agents commit here and **`git push origin development`**. |
| **`master`** | **Production line** (deployments such as amvara9 typically follow **`master`**). Updated **only** when promoting from **`development`**. |

### When to merge `development` → `master` (and push `master`)

Merge **only** if **at least one** applies:

1. **Night promote window (default)** - When the ≥24h cadence is due (`AGENT_PROMOTE_INTERVAL_HOURS`), batch-integrate tested commits from **`development`** into **`master`** and push (triggers **Deploy to amvara9**) **only inside** **02:00-05:00 Europe/Madrid** (end exclusive). Implemented by **`scripts/promote-development-to-master.sh`** (step **009**). Override with `AGENT_PROMOTE_WINDOW_*` or disable the clock gate with `AGENT_PROMOTE_WINDOW=0`. See [0113-amvara9-deploy-downtime-window.md](0113-amvara9-deploy-downtime-window.md).
2. **Big production change** - Material impact: security, payments, data integrity, critical user-visible breakage, blocking migrations, multi-tenant risk, etc. Document why in commit/PR. Daytime ship needs **`AGENT_PROMOTE_FORCE=1`** or a manual merge (only human force bypasses the night window).
3. **Urgent / explicit production** - The **GitHub issue** or **human** says **urgent**, **hotfix**, **production**, **deploy now**, or similar. Use label **`production-urgent`** when applicable. Daytime cutover still needs **`AGENT_PROMOTE_FORCE=1`** (or a manual merge).
4. **Verified security / production-urgent (automatic)** - After the tester marks **PASS** and the closer archives a **`CLOSED-#N-…`** task, step **009** skips the 24h cadence when pending commits reference issue **#N** with label **`security`** or **`production-urgent`**. The **night window still applies**. Disable with **`AGENT_PROMOTE_SECURITY_FORCE=0`**.

All of the above still land on **`development` first**. Production is always **`development` → `master`** after tests, never a direct commit to **`master`**.

If **none** of the above applies: **push `development` only**; do **not** merge to **`master`** (the next night promote window will ship pending commits).

**Cursor / agents:** **`.cursor/rules/git-development-branch-workflow.mdc`** (`alwaysApply: true`) encodes this; it overrides looser “push master every time” habits.

**Committer agent:** Changelog and version bumps happen on **`development`**; merging to **`master`** is a **separate** step (**009** / promote script) that follows the table above.

### Sync before edits (multi-agent)

Multiple agents push to **`development`**. **Before any step that edits the repo** (application code, **`agents2/tasks/*.md`**, **`CHANGELOG.md`**, etc.), integrate the latest remote state:

- **Humans / Cursor without the shell loop:** run **`./scripts/git-sync-development.sh`** from the repo root (or the equivalent **`git fetch`** + **`git pull --rebase --autostash origin development`** on **`development`**).
- **`agents2/pos-cursor-loop.sh`:** runs that script **at the start of each agent step** (001, 006×5, 002, 003, 004, 007). Set **`AGENT_GIT_SYNC=0`** only to skip (offline debugging).
- **Before push:** pull/rebase again after your commit so **`git push origin development`** does not regress or race another agent.

This is **remote integration** (fetch/pull/rebase), not “open a GitHub PR before every edit.” Use normal PRs when your team wants human review before merging a branch; day-to-day **`development`** still needs **pull/rebase** so agents do not overwrite each other’s work.

---

## Roles (mapping from mac-stats-reviewer)

| mac-stats-reviewer agent | POS role | Typical inputs | Writes / edits |
|--------------------------|----------|----------------|----------------|
| **001 Log reviewer** (`001-gh-reviewer.md`) | **GitHub → FEAT; logs → NEW** | **Issues + security advisories:** up to **3 × `FEAT-…`** / run for **feature coders** (×5 in loop). Advisories (`triage` / `draft` / `published`) get a tracking issue (body key **`security-advisory: GHSA-…`**) then **`FEAT-`**. Prefer advisories over ordinary issues. **Logs:** **`NEW-…`** only for concrete Docker log incidents | **`agents2/tasks/`** only. **`gh`** on **`satisfecho/pos`** issues and **`repos/…/security-advisories`**. See **001** prompt - never use **`NEW-`** for GitHub-sourced work. |
| **005 Marketing repos reviewer** (`005-marketing-repos-reviewer.md`) | **NNN_slug org repos → register / deploy / FEAT-MKT** | Preflight scans **`satisfecho/*`** repos named **`NNN_slug`** (e.g. **`083_wimpi`**) for pushes and open issues | **`config/marketing-sites.json`**, **`front/sites/<slug>/`**, **`FEAT-MKT-…`** tasks; triggers **`Deploy to amvara9`** when bundles change. Live at **`https://www.satisfecho.de/<slug>/`**. |
| **008 Enhancement reviewer** (`008-enhancement-reviewer.md`) | **Weekly repo health → FEAT-0 / NEW-0** | Preflight scans docs/changelog drift, demo seeds (`check_demo_tables` / waiting list / products / delivery orders / delivery settings), task-queue depth (~7d cadence). When **`PAUSE new_backlog`** or deep NEW with only **owned** docs/changelog **`SIGNAL`** themes (no failing demo SIGNAL), **stamp only** (`FEAT: 0 \| NEW: 0`) - no new task files except a new unqueued product/demo finding. Stamp file is capped via **`scripts/rotate-008-time-of-last-review.sh`** (keep last ~100 lines; older → **`time-of-last-review.archive.txt`**). | **`agents2/tasks/`** only (**`FEAT-0-*`**, **`NEW-0-*`**); digest **`$AGENT_LOOP_TMP/008-latest-context.txt`**. Override: **`AGENT_ENHANCEMENT_REVIEWER_ALWAYS=1`**. |
| **011 Upstream monitor** (`011-upstream-monitor.md`) | **Weekly public upstreams → POS issues** | Preflight reads **`config/upstream-watch.json`** (URY `ury-erp/ury`, FloCafe `FreeOpenSourcePOS/FloCafe`, NodeDR OrderRestro `Raktim94/nodedr-restaurant-pos`, TastyIgniter `tastyigniter/TastyIgniter`). GitHub is called only when **`interval_days`** (default **7**) have passed, or **`UPSTREAM_WATCH_FORCE=1`**. First scan baselines cursors and files nothing. Later **`CHANGE`** lines (commit subjects, release tag, open milestones, public doc headings such as OrderRestro `ROADMAP.md` and FloCafe `CHANGELOG.md`) wake the agent, which may open at most **3** adaptation issues on **`satisfecho/pos`** (one per project) with body key **`upstream-watch: owner/repo@ref`**. Separate from **005** marketing repos. | Issues on **`satisfecho/pos`** only (no **`FEAT-*`** files; **001** queues those). Stamp **`agents2/011-upstream-monitor/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/011-latest-context.txt`**. Override: **`AGENT_UPSTREAM_MONITOR_ALWAYS=1`**. |
| **013 Weekly blog** (`013-weekly-blog.md`) | **Weekly CHANGELOG digest → `/news`** | Preflight (`scripts/weekly-blog-preflight.sh`) due about every **7 days**. Material Added/Changed CHANGELOG / CLOSED tasks → at most **one** English post under **`front/public/news/`**. Empty week → **`needs-human`** GitHub issue (optional Discord when **`POS_NEWS_DISCORD_WEBHOOK_URL`** is set). Skipped in **prod-ops**. | Posts + `index.json` / sitemap; stamp **`agents2/013-weekly-blog/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/013-latest-context.txt`**. Override: **`AGENT_WEEKLY_BLOG_ALWAYS=1`**. Docs: **`docs/0109-public-news-blog.md`**. |
| **014 Console reviewer** (`014-console-reviewer.md`) | **Weekly browser console → `console-error` issues** | Preflight (`scripts/console-reviewer-preflight.sh`) due about every **7 days**. Runs Puppeteer `front/scripts/test-console-clean.mjs` on public + staff routes. **Hard skip** when any open issue has label **`console-error`** (dedupe). Cap **3** new issues per run with body key **`console-review: <fingerprint>`**. Skipped in **prod-ops**. | Issues on **`satisfecho/pos`**; stamp **`agents2/014-console-reviewer/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/014-latest-context.txt`**. Override: **`AGENT_CONSOLE_REVIEWER_ALWAYS=1`**. Allow with open issues only via **`AGENT_014_ALLOW_WITH_OPEN=1`**. Tracking: GitHub **#533**. |
| **015 Code reviewer** (`015-code-reviewer.md`) | **Weekly senior review → `code-review` issues** | Preflight (`scripts/code-reviewer-preflight.sh`) due about every **7 days**. Digest lists recent `development` commits/paths. Focus: security, concrete bugs, real duplication (think first; cap **2** issues). **Hard skip** when any open **`code-review`** issue exists. Skipped in **prod-ops**. | Issues on **`satisfecho/pos`**; stamp **`agents2/015-code-reviewer/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/015-latest-context.txt`**. Override: **`AGENT_CODE_REVIEWER_ALWAYS=1`**. Allow with open issues via **`AGENT_015_ALLOW_WITH_OPEN=1`**. Notes: **`agents2/015-code-reviewer/NOTES.md`**. Tracking: GitHub **#544**. |
| **016 Security police** (`016-security-police.md`) | **Weekly security hunt → `security-police` issues** | Preflight (`scripts/security-police-preflight.sh`) due about every **7 days**. Digest lists recent commits plus **hot paths** (auth, tenant, payments, public APIs, uploads). Cap **2** issues (`security` + `security-police`; no PoCs). **Hard skip** when any open **`security-police`** issue exists. Skipped in **`prod-ops`**. | Issues on **`satisfecho/pos`**; stamp **`agents2/016-security-police/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/016-latest-context.txt`**. Override: **`AGENT_SECURITY_POLICE_ALWAYS=1`**. Allow with open issues via **`AGENT_016_ALLOW_WITH_OPEN=1`**. Notes: **`agents2/016-security-police/NOTES.md`**. Policy: **`SECURITY.md`**, **`docs/0114-security-program.md`**. |
| **017 Dependabot steward** (`017-dependabot-steward.md`) | **Drain Dependabot PRs (silent)** | Preflight + local steward: rebase conflicts; squash-merge **one** safe green patch/minor per cycle. **Goal: empty PR queue.** Majors are not auto-merged; clear them with a **coordinated exact-pin** upgrade on `development`, then close superseded PRs. Lessons: **`agents2/017-dependabot-steward/NOTES.md`**. Exact pins: **`scripts/check-npm-exact-pins.py`**. Skipped in **`prod-ops`**. Disable: **`AGENT_DEPENDABOT_STEWARD=0`**. | Stamp / `last-actions.json`; digest **`$AGENT_LOOP_TMP/017-latest-context.txt`**. |
| **018 Design reviewer** (`018-design-reviewer.md`) | **Daily rotating UI surface → `design-review` issues** | Preflight (`scripts/design-review-preflight.sh`) due about every **24h**. Surface rotates by day-of-year from **`config/design-review-surfaces.json`** (landing, public menu, delivery, book, platform, waiter, …). Runs `front/scripts/test-design-review-surface.mjs` for overlap / oversized sticky heuristics. Cap **2** issues. **Hard skip** when any open **`design-review`** issue exists. Skipped in **`prod-ops`**. | Issues on **`satisfecho/pos`**; stamp **`agents2/018-design-reviewer/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/018-latest-context.txt`**. Override: **`AGENT_DESIGN_REVIEWER_ALWAYS=1`**. Notes: **`agents2/018-design-reviewer/NOTES.md`**. |
| **019 Code Scanning fixer** (`019-code-scanning-fixer.md`) | **One CodeQL alert per cycle (security-first)** | Preflight picks one alert still **open on `development`** (errors first). Skips **promote-pending** (fixed on development, open on master). Fixes path injection / secret logs / redirects; dismisses test-script noise only. Do **not** open promote-only issues (that stalled the queue). Skipped in **`prod-ops`**. Disable: **`AGENT_CODE_SCANNING_FIXER=0`**. | Stamp **`agents2/019-code-scanning-fixer/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/019-latest-context.txt`**. Notes: **`agents2/019-code-scanning-fixer/NOTES.md`**. |
| **021 Idle improvement** (no separate prompt) | **Wake one existing reviewer when idle** | After closer, if the live queue is empty (parked waiting-for-human **FEAT** does not count) and no candidate reviewer stamped in the last **30** minutes, pick **one** of **008 / 014 / 015 / 016 / 018 / 019** (oldest stamp; honor existing hard-skips). Caps and fingerprints stay those of the reused reviewer. Interval default **6h**; per-reviewer min **24h**. Disable: **`AGENT_IDLE_IMPROVE=0`**. Skipped in **`prod-ops`**. Does **not** generate load for its own sake. | Stamp **`agents2/021-idle-improvement/time-of-last-review.txt`**. Digest **`$AGENT_LOOP_TMP/021-latest-context.txt`**. Preflight: **`scripts/idle-improvement-preflight.sh`**. |
| **002 Coder** (`002-coder-backend/CODER.md`) | **Implementer (main)** | **NEW** → **wip**; also continues **wip** when no **NEW** (orchestrator runs this step if **`NEW-*.md`** or **`WIP-*.md`** exists) | **`back/`**, **`front/`**, tests; task file status + **Testing instructions**; then **untested**. |
| **006 Feature coder** (`010-feature-coder.md`) | **Implementer (FEAT queue)** | **`FEAT-*.md`** (including **`FEAT-MKT-*`** for marketing repos) → **wip** | POS **`back/`/`front/`** or sibling marketing repo per task. |
| **003 Tester** (`TESTER.md`) | **Verifier** | **untested** → **testing** | Appends **Test report**; **closed** or back to **wip** on failure. Uses **`pytest`** (Docker), **`node front/scripts/…`**, **`npm run test:*`** per task. |
| **004 Closing reviewer** (`CLOSING-REVIEWER-PROMPT.md`) | **Archivist** | **closed** tasks | Prepends **Closing summary**; moves file to **`agents2/tasks/done/YYYY/MM/DD/`** (date from `CLOSED-YYYYMMDD-…`; use **`scripts/move-agent-task-to-done.sh`**). |
| **007 Committer** (`040-committer.md`) | **Changelog / version / commit** | `git status` in POS root | **`CHANGELOG.md`**, version bump; **stages and commits** finished work on **`development`**; **`Refs #N`** in message; **`scripts/link-commit-to-github-issues.sh`** comments on issues after push. Does **not** rewrite app logic. |

**Orchestrator / release-watcher** (mentioned in mac-stats-reviewer `README.md`): optional Cursor threads or human. POS **security police** is agent **016** (see table above).

---

## Task workflow (from `agents2/TASKS-README.md`)

Adapted filename pattern and statuses - **same semantics** as mac-stats-reviewer.

### Filename pattern

`<STATUS>-<YYYYMMDD-HHMM>-<slug>.md`  
Examples: `FEAT-20260323-1030-github-issue-50.md` (GitHub → feature coder), `NEW-20260323-1100-haproxy-503-logs.md` (logs → main coder), `WIP-20260323-1200-fix-rate-limit-banner.md`

### Statuses

| Status | Meaning | Who moves it |
|--------|---------|----------------|
| **new** | Defined, not started | Coder picks → **wip** |
| **feat** | Feature-sized task (optional) | Feature coder picks → **wip** |
| **wip** | Active implementation | Coder → **untested** when done + testing instructions added |
| **untested** | Ready for verification | Tester → **testing** |
| **testing** | Under test | Tester → **closed** (pass) or **wip** (fail) |
| **closed** | Verified | Closing reviewer prepends summary → archives under **`agents2/tasks/done/YYYY/MM/DD/`** (same basename; full date from `CLOSED-YYYYMMDD-…`). Use **`./scripts/move-agent-task-to-done.sh`**. |

### Flow

```text
  new   ─┐
         ├─→  wip  →  untested  →  testing  →  closed  →  (done/YYYY/MM/DD/)
  feat  ─┘
```

**Rules of thumb (no skipping):**

- **new/feat → wip** when work starts (one clear owner per task in **wip**).
- **wip → untested** only after **Testing instructions** are appended (What to verify / How to test / Pass-fail criteria), same structure as mac-stats-reviewer’s coder prompt.
- **untested → testing → closed** (or **testing → wip** for rework).
- **closed → done/YYYY/MM/DD/** after closing reviewer adds the **Closing summary** at the **top** of the file (see **Done archive layout** below).

**Tester loop protection (from `TESTER.md`):** if the same task fails verification more than **three** times, stop cycling; document in **Test report**, close per team policy (mac-stats-reviewer moves to **closed** with explanation).

**Deploy-blocker archive:** when prod verification **FAIL**s only because the fix is on **`development`** but not yet on **`master`** / amvara9 (failed or blocked **Deploy to amvara9**), do **not** keep cycling **testing → wip → untested**. Archive the task (**`CLOSED-…`** → **`done/YYYY/MM/DD/`**) with a **Closing summary** noting the deploy blocker; resume after promotion + green deploy (see **#212** / **WIP-195**).

---

## Agent loop script (`agents2/pos-cursor-loop.sh`)

Same idea as **mac-stats-reviewer** `agents/run.sh`, but named for clarity: one entrypoint to run **log reviewer (001) → feature coder (up to ×5) → coder → tester → closing reviewer → committer** on a timer, or single steps. Prefer **`./agents2/pos-cursor-loop.sh`** (legacy **`agents/`** path resolves via the **`agents` → `agents2`** symlink when present).

| Invocation | Behaviour |
|------------|-----------|
| **`./agents2/pos-cursor-loop.sh`** | Full cycle every **`AGENT_LOOP_SLEEP_MINUTES`** (default **5**); requires **`cursor-agent`** on `PATH`. |
| **`./agents2/pos-cursor-loop.sh log`** (or **`log-reviewer`**, **`001`**) | Run **001** log / incident reviewer **only if** the shell preflight finds work: open GitHub issues not yet linked from a root **`agents2/tasks/*.md`** (`#NN` / `issues/NN`), open repository **security advisories** (`triage` / `draft` / `published`) with no **`GHSA-…`** in root tasks **or** **`agents2/tasks/done/**/*.md`** (archived CLOSED/REJECTED) **or** a GitHub issue (any state) whose body has **`security-advisory: GHSA-…`**, or Docker log lines matching incident heuristics. Otherwise **001** skips **`cursor-agent`** (saves tokens). Digest: **`$AGENT_LOOP_TMP/001-latest-context.txt`** (default **`$TMPDIR/pos-agent-loop/`**). Override: **`AGENT_LOG_REVIEWER_ALWAYS=1`** or **`AGENT_001_SKIP_PREFLIGHT=1`**. |
| **`./agents2/pos-cursor-loop.sh marketing`** (or **`mkt`**, **`005`**) | Run **005** marketing repos reviewer **only if** preflight finds new/changed **`NNN_slug`** org repos, deploy candidates, or untracked issues in those repos. Digest: **`$AGENT_LOOP_TMP/005-latest-context.txt`**. Override: **`AGENT_MARKETING_REVIEWER_ALWAYS=1`** or **`AGENT_005_SKIP_PREFLIGHT=1`**. |
| **`./agents2/pos-cursor-loop.sh enhancement`** (or **`enhance`**, **`008`**) | Run **008** enhancement reviewer **only if** preflight finds weekly due (**≥7d** since last stamp) or improvement **SIGNAL** lines (docs drift, demo seeds, queue backlog). Digest: **`$AGENT_LOOP_TMP/008-latest-context.txt`**. Override: **`AGENT_ENHANCEMENT_REVIEWER_ALWAYS=1`** or **`AGENT_008_SKIP_PREFLIGHT=1`**. |
| **`./agents2/pos-cursor-loop.sh upstream`** (or **`011`**) | Run **011** upstream monitor **only if** the weekly interval has elapsed **and** preflight sees public changes since **`agents2/011-upstream-monitor/last-scan.json`**. Watch list: **`config/upstream-watch.json`**. Digest: **`$AGENT_LOOP_TMP/011-latest-context.txt`**. Override: **`AGENT_UPSTREAM_MONITOR_ALWAYS=1`** or **`AGENT_011_SKIP_PREFLIGHT=1`**. |
| **`./agents2/pos-cursor-loop.sh blog`** (or **`weekly-blog`**, **`013`**) | Run **013** weekly blog **only if** ≥7d since stamp (or always overrides). Publishes at most one **`front/public/news/`** post or opens a **`needs-human`** empty-week issue. Digest: **`$AGENT_LOOP_TMP/013-latest-context.txt`**. Override: **`AGENT_WEEKLY_BLOG_ALWAYS=1`** or **`AGENT_013_SKIP_PREFLIGHT=1`**. See **`docs/0109-public-news-blog.md`**. |
| **`./agents2/pos-cursor-loop.sh console`** (or **`console-review`**, **`014`**) | Run **014** console reviewer **only if** ≥7d since stamp **and** no open **`console-error`** issues. Digest: **`$AGENT_LOOP_TMP/014-latest-context.txt`**. Override: **`AGENT_CONSOLE_REVIEWER_ALWAYS=1`**; allow with open issues: **`AGENT_014_ALLOW_WITH_OPEN=1`**. |
| **`./agents2/pos-cursor-loop.sh code-review`** (or **`code`**, **`015`**) | Run **015** senior code reviewer **only if** ≥7d since stamp **and** no open **`code-review`** issues. Digest: **`$AGENT_LOOP_TMP/015-latest-context.txt`**. Override: **`AGENT_CODE_REVIEWER_ALWAYS=1`**; allow with open issues: **`AGENT_015_ALLOW_WITH_OPEN=1`**. |
| **`./agents2/pos-cursor-loop.sh security-police`** (or **`security`**, **`016`**) | Run **016** security police **only if** ≥7d since stamp **and** no open **`security-police`** issues. Digest: **`$AGENT_LOOP_TMP/016-latest-context.txt`**. Override: **`AGENT_SECURITY_POLICE_ALWAYS=1`**; allow with open issues: **`AGENT_016_ALLOW_WITH_OPEN=1`**. |
| **`./agents2/pos-cursor-loop.sh dependabot`** (or **`dependabot-steward`**, **`017`**) | Run **017** Dependabot steward when open Dependabot PRs exist: local **`@dependabot rebase`**, **one** safe squash-merge when CI green, optional cursor for stuck/CI. Digest: **`$AGENT_LOOP_TMP/017-latest-context.txt`**. No issues. Override: **`AGENT_DEPENDABOT_STEWARD_ALWAYS=1`**. |
| **`./agents2/pos-cursor-loop.sh design-review`** (or **`design`**, **`018`**) | Run **018** design reviewer **only if** ≥24h since stamp **and** no open **`design-review`** issues. Digest: **`$AGENT_LOOP_TMP/018-latest-context.txt`**. Override: **`AGENT_DESIGN_REVIEWER_ALWAYS=1`**. |
| **`./agents2/pos-cursor-loop.sh code-scanning`** (or **`codeql`**, **`019`**) | Run **019** Code Scanning fixer when open alerts exist and no open **`code-scanning`** issue. Digest: **`$AGENT_LOOP_TMP/019-latest-context.txt`**. Override: **`AGENT_CODE_SCANNING_FIXER_ALWAYS=1`**. |
| **`./agents2/pos-cursor-loop.sh idle`** (or **`idle-improve`**, **`021`**) | Run **021** idle improvement **only if** the live queue is empty and a reused reviewer is eligible. Wakes **one** of **008 / 014 / 015 / 016 / 018 / 019**. Digest: **`$AGENT_LOOP_TMP/021-latest-context.txt`**. Disable: **`AGENT_IDLE_IMPROVE=0`**. Defaults: interval **6h**, reviewer min **24h**. |
| **`./agents2/pos-cursor-loop.sh coder`** | Run coder step if **`NEW-*.md`** or **`WIP-*.md`** exists (and prompt file present). Prefer finishing **NEW** first; **WIP** continues in-progress work. |
| **`./agents2/pos-cursor-loop.sh tester`** | Run tester if **`UNTESTED-*.md`** or in-progress **`TESTING-*.md`** exists (so interrupted runs are not stuck). |
| **`./agents2/pos-cursor-loop.sh feat`** | Run feature coder if **`FEAT-*.md`** exists **and** preflight finds at least one actionable task (not parked **waiting for human**). Digest: **`$AGENT_LOOP_TMP/006-latest-context.txt`**. Override: **`AGENT_FEAT_REVIEWER_ALWAYS=1`** or **`AGENT_006_SKIP_PREFLIGHT=1`**. |
| **`./agents2/pos-cursor-loop.sh closing-review`** | Run closer if **`CLOSED-*.md`** still in **`agents2/tasks/`**. |
| **`./agents2/pos-cursor-loop.sh committer`** | Run committer if POS repo has unstaged/staged changes. |
| **`./agents2/pos-cursor-loop.sh promote`** (or **`009`**, **`deploy`**) | Run **009** promote: merge **`development` → `master`** via **`scripts/promote-development-to-master.sh`** when cadence allows (≥24h) **and** the night window is open (default **02:00-05:00 Europe/Madrid**), and development is ahead. No **`cursor-agent`**. Disable with **`AGENT_PROMOTE=0`**. |
| **`./agents2/pos-cursor-loop.sh help`** | Usage. |

**Host roles:**

| Host | Checkout | Loop mode | Role |
|------|----------|-----------|------|
| **amvara3** | `development` | `AGENT_LOOP_MODE=full` (default) | Coding agents, FEAT intake, committer, **009 promote** (`development` → `master`) |
| **amvara9** | `master` (`/development/pos`) | `AGENT_LOOP_MODE=prod-ops` | Docker log preflight + severe-log GitHub alerts only. **No** `git-sync-development`, coding, or promote. Deploy is **GitHub Actions** on push to `master` (SSH reset to `master`). |

Set prod-ops in `/etc/default/pos-cursor-loop` on amvara9 (`AGENT_LOOP_MODE=prod-ops`), then `systemctl restart pos-cursor-loop`.

**Keep the loop running (reboot-safe):** on the host (e.g. amvara9 / amvara3), install once as root:

```bash
./scripts/install-pos-cursor-loop-systemd.sh
```

That installs **`pos-cursor-loop.service`** (`Restart=always`, enabled on boot), writes optional overrides to **`/etc/default/pos-cursor-loop`**, and adds a **cron watchdog every 5 minutes** (`scripts/watchdog-pos-cursor-loop.sh`) so a stopped unit is started again. Log: **`tmp/pos-cursor-loop.log`**. Status: **`systemctl status pos-cursor-loop`** or **`./scripts/watchdog-pos-cursor-loop.sh --status`**. Uninstall: **`./scripts/install-pos-cursor-loop-systemd.sh --uninstall`**.

**Git sync stuck (process alive, no FEAT intake):** stamp-only dirty reviewer files used to conflict under **`git pull --rebase --autostash`**, leave unmerged paths, and skip every agent step while the pid stayed healthy. Prevention:

1. **`scripts/git-sync-development.sh`** discards allowlisted stamp dirt before pull; on unmerged paths it exits **2** and writes **`tmp/agent-git-sync-blocked.txt`**.
2. **CHANGELOG.md (recurring amvara3 case):** Sync **parks** local-only Unreleased bullets before pull and **auto-unions** `CHANGELOG.md`-only conflicts (`scripts/git-sync-merge-changelog.py`). Disable with **`AGENT_GIT_SYNC_CHANGELOG_AUTO=0`**.
3. **Large dirty trees:** If non-stamp dirt is huge (default ≥**60** paths, or CHANGELOG dirty with ≥**30** other paths), sync **auto-shelves** to `wip/agent-host-autoshelve-*`, pushes, and hard-resets `development` to `origin/development` so the loop cannot stay blocked for days. Disable with **`AGENT_GIT_SYNC_AUTOSHELVE=0`**. After reset, sync **restores** root `agents2/tasks/{FEAT,WIP,UNTESTED,…}-*.md` from the shelf branch and writes **`tmp/agent-autoshelve-last.txt`**. Prefer committing via **007** so this never fires. **Prevention (2026-12-06):** the full cycle runs **committer after each FEAT** (`AGENT_FEAT_COMMIT_AFTER=1`) and skips further FEAT slots when dirty paths stay ≥ **`AGENT_FEAT_DIRT_GATE`** (default **25**). **Branch housekeeping:** keep **`master`**, **`development`**, and any human WIP with unique product work (e.g. **`gilberto-dev`**). Old **`wip/agent-host-autoshelve-*`** remotes are pruned by **`scripts/prune-agent-host-autoshelve-branches.sh`** (keep newest **`AGENT_AUTOSHELVE_KEEP`**, default **2**): after each autoshelve in **`git-sync-development.sh`**, and once per full loop cycle. Disable with **`AGENT_AUTOSHELVE_PRUNE=0`**. Dry-run: **`AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1`**. Empty inventory is success (exit **0**, message `no matching remote branches`). Keep-2 is a rolling backup, not a merge check: leftover shelves can already be fully on **`development`**. After a review (issue **#576** pattern), **`AGENT_AUTOSHELVE_KEEP=0`** deletes remaining matching remotes. Never delete **`master`**, **`development`**, or human WIP with unique product work. Do not delete closed feature branches until you confirm the work landed elsewhere or is abandoned.
4. **`scripts/watchdog-pos-cursor-loop.sh`** alerts when the block stamp is older than **`AGENT_GIT_SYNC_BLOCK_ALERT_MINUTES`** (default **30**). It first runs **`scripts/recover-agent-git-sync-block.sh`** (abort merge/rebase, hard-reset tracked conflicts, re-sync). Disable with **`AGENT_GIT_SYNC_AUTO_RECOVER=0`**. Only if recovery fails does it open one GitHub issue (`agent-loop-blocker: git-sync`).
5. **Delegation:** Coding loop host is **amvara3** (`/home/amvara/projects/pos`). Stamp path **`/development/pos`** is **amvara9** (production checkout). Do **not** park a FEAT as waiting-for-human when SSH can recover: on the host run **`./scripts/recover-agent-git-sync-block.sh`**, or from a laptop with SSH use **`AGENT_GIT_SYNC_REMOTE_HOST=amvara9 AGENT_GIT_SYNC_REMOTE_PATH=/development/pos AGENT_GIT_SYNC_RETURN_BRANCH=master ./scripts/recover-agent-git-sync-block.sh`**. See **`docs/pos-dev-amvara3.md`**.

**Legacy background loop (no systemd):** **`./scripts/start-pos-cursor-loop-background.sh`** (or **`--restart`**) runs the full cycle under **`nohup`**; pid **`tmp/pos-cursor-loop.pid`**, log **`tmp/pos-cursor-loop.log`**. The watchdog falls back to this path when the systemd unit is not enabled.

**Script self-reload (#509):** The infinite loop **`exec`s** itself when **`agents2/pos-cursor-loop.sh`** changes on disk (inode/size/mtime fingerprint), so lookback clamp + severe-cooldown fixes do not stay stuck behind a months-old bash process. Disable with **`AGENT_LOOP_SELF_REEXEC=0`**. Prefer **`--restart`** / **`systemctl restart pos-cursor-loop`** after pulling orchestrator changes if you need the new code before the next sleep wakes.

**001 - if `gh issue list` fails:** preflight retries with **`gh api repos/<owner>/<repo>/issues?state=open&per_page=40`** (issues only, PRs excluded) so **`G001_UNTRACKED_ISSUES`** and the digest can still see new work when the REST call succeeds.

**001 - GitHub not authenticated:** If **`gh`** stderr indicates **401** / bad credentials, **`pos-cursor-loop.sh`** prints a **stderr banner** on the console and sets **`G001_GH_AUTH_FAILED=1`** in the digest summary; **`gh` stderr** is appended under **`=== gh issue list stderr ===`** / **`gh api`** sections.

**Git:** **`scripts/git-sync-development.sh`** runs only when a step actually has work (unless **`AGENT_GIT_SYNC=0`**): **001** syncs only when its preflight gate opens; **002-004 / 006-007** sync only when their queue (or, for **007**, uncommitted changes) is non-empty. See **Sync before edits (multi-agent)** above.

**Prefer config over parking:** For multi-option product choices (modes, surfaces, thresholds), **010** ships a setting with a sensible default instead of waiting on GitHub. Park only for hard gates (secrets, irreversible ops, legal, paid third-party, or the issue says wait). See **`agents2/010-feature-coder.md`** and **`agents2/TASKS-README.md`**.

**Idle improvement (#673):** After the closer and before the committer, **021** runs only when product queues are empty and cadence reviewers did not just stamp. It reuses **008 / 014 / 015 / 016 / 018 / 019** instead of a parallel research agent. One reviewer per sweep; existing hard-skips, fingerprints, and issue caps still apply. Empty findings / stamp **CLEAN** are success. Do **not** file cosmetic issues to keep host load high. Config: **`AGENT_IDLE_IMPROVE`** (default **1**), **`AGENT_IDLE_IMPROVE_INTERVAL_HOURS`** (default **6**), **`AGENT_IDLE_REVIEWER_MIN_HOURS`** (default **24**), **`AGENT_IDLE_SKIP_RECENT_MINUTES`** (default **30**). Regression: **`bash scripts/test-idle-improvement.sh`**.

**Stale waiting FEAT → REJECTED:** Each cycle, before the **006** batch, **`scripts/agent-feat-stale-waiting-reject.sh`** archives **FEAT** tasks that are **waiting for human** with a **`Waiting notice posted:`** stamp older than **`AGENT_FEAT_WAITING_REJECT_DAYS`** (default **30**) and no non-agent issue reply. Files become **`REJECTED-…`** under **`agents2/tasks/done/YYYY/MM/DD/`**; the script comments on the linked issue and closes it as **not planned** unless **`AGENT_FEAT_STALE_CLOSE_ISSUE=0`**. Disable with **`AGENT_FEAT_STALE_REJECT=0`**.

**Token-saving gates:** **002 / 003 / 004 / 006 / 007** skip **`cursor-agent`** and **skip git sync** when there is no matching task file at **`agents2/tasks/`** root or (committer) no unstaged/staged diff. For **003**, “matching” means **`UNTESTED-*.md`** or **`TESTING-*.md`** (unfinished test runs stay in the queue). **006** runs at most five times per cycle and **stops the FEAT batch early** when no **`FEAT-*.md`** remains **or** when every **FEAT** task is parked **waiting for human** (one waiting GitHub comment + **`Waiting notice posted:`** stamp in the task file; no further **010** runs or issue comments until a human replies - **`scripts/agent-feat-waiting-human-preflight.sh`**). **001** adds a **preflight digest** (issues + security advisories + log heuristics). **Committer** in **`agents2/pos-cursor-loop.sh`** runs **`040-committer.md`** via **`cursor-agent`** by default when there are non-stamp changes (**`AGENT_COMMITTER_USE_CURSOR`** default **1**). **Stamp-only** dirty trees (allowlisted `time-of-last-review.txt` / `last-scan.json` under **001/005/008/011**) are **not** committed (**`AGENT_COMMITTER_LOCAL`**, default on): leave stamps local until a later commit that includes real code/docs/task work (#313). After a new commit, **`scripts/link-commit-to-github-issues.sh`** posts on linked GitHub issues.

**Wall-clock limits (stuck-loop guard):** **`agents2/pos-cursor-loop.sh`** wraps every **`cursor-agent`** invocation with a per-step timeout (GNU **`timeout`** when on `PATH`, else a bash fallback). Defaults: **`AGENT_CURSOR_TIMEOUT_MINUTES=25`** for most steps; **`AGENT_TESTER_TIMEOUT_MINUTES=32`** for **003** (deploy polling + production checks). On timeout (exit **124**) the orchestrator logs and **continues the loop** (same as a non-zero exit); **`TESTING-*.md`** / **`WIP-*.md`** are picked up on the next cycle. Set **`AGENT_CURSOR_TIMEOUT=0`** to disable limits. Legacy **`run-agents.sh`** used **`timeout 15m`** for **goose**; the cursor loop had no equivalent until this guard.

**Further token / cost ideas (not all implemented):**

- **Raise `AGENT_LOOP_SLEEP_MINUTES`** when the queue is usually empty - fewer full cycles.
- **`AGENT_GIT_SYNC=0`** on a laptop loop - saves network; use when you know nobody else is pushing.
- **Committer (`agents2/pos-cursor-loop.sh`):** **`AGENT_COMMITTER_USE_CURSOR`** defaults to **1** - **`cursor-agent`** runs **`040-committer.md`** when there are uncommitted **non-stamp** changes. **Stamp-only** trees (001/005/008/011 reviewer stamps and `last-scan.json`) are **skipped** by **`AGENT_COMMITTER_LOCAL`** (default on): no chore stamp commit, no cursor-agent; files stay dirty until bundled with real work (#313). The committer commits when work looks complete, writes a human-readable **`CHANGELOG.md`**, includes **`Refs #N`** in the commit message, and the loop runs **`scripts/link-commit-to-github-issues.sh`** after a new commit. Set **`AGENT_COMMITTER_USE_CURSOR=0`** only to disable automatic cursor committer.
- **Local LLM (Ollama → llama.cpp):** **`cursor-agent`** is still required for steps that edit **`back/`**, **`front/`**, and run tools inside Cursor. Local models cannot replace that without a separate "apply patch + run tests" runner. What *does* help is **cheap triage** and, by default, no `cursor-agent` for **non-severe** log-only noise when GitHub preflight succeeded and there are no untracked issues (**`AGENT_001_LOCAL_LOG_REVIEWER`**, default on - see below). Local model **`SKIP`** still clears **`G001_LOG_SIGNALS`** when triage runs for ordinary noise; **`ESCALATE`** no longer forces **`cursor-agent`** in that log-only + empty-queue case unless **`AGENT_001_LOCAL_LOG_REVIEWER=0`**. Standing **ASGI / Internal Server** hits are special (#477):
  - **`G001_SEVERE_LOG_SIGNALS`**: set when Docker hits include **`Exception in ASGI`** or **`Internal Server`** (not TS/NG compiler noise or scanner 404s). These **always** bypass the local log-reviewer skip: **`cursor-agent`** runs, and local LLM triage **cannot** clear the flag.
  - **`AGENT_001_SEVERE_LOG_ESCALATE`** (default **not 0**): **`scripts/agent-001-escalate-severe-logs.sh`** opens a **deduped** tracking GitHub issue (`agent-log-incident: severe` + fingerprint) without pasting raw log blobs. Set to **0** to skip deterministic create (cursor still runs for severe). Also skips re-create for **`AGENT_001_SEVERE_COOLDOWN_HOURS`** (default **48**) after a matching fingerprint was closed (`ISSUE_COOLDOWN`) so stale Docker lines cannot re-file immediately (#492). Related ASGI/ISE fingerprints (`asgi-exception`, `internal-server`, `asgi-exception+internal-server`) share one open/cooldown family so a closed sibling cannot re-file under a combined fingerprint (#518).
  - **`docker logs --since`**: taken from the **latest** ISO in **`agents2/001-gh-reviewer/time-of-last-review.txt`** (append-only; **`scripts/rotate-001-time-of-last-review.sh`** caps the active file). Using the first line previously re-matched months-old ASGI 500s (#491). Clamped by **`AGENT_001_LOG_LOOKBACK_MAX_HOURS`** (default **24**) so even a bad stamp cannot scan months of buffer (#492).
  - **`AGENT_001_LOCAL_LOG_REVIEWER`** (default **not 0**): **`agents2/pos-cursor-loop.sh`** does **not** invoke **`cursor-agent`** for **001** when **`G001_GH_OK=1`**, **`G001_UNTRACKED_ISSUES=0`**, **`G001_LOG_SIGNALS=1`**, and **`G001_SEVERE_LOG_SIGNALS=0`** (ordinary Docker heuristics only, GitHub queue empty). **Preflight** and optional **Ollama/llama triage** still run; a one-line stamp is appended to **`agents2/001-gh-reviewer/time-of-last-review.txt`** and the digest gets **`=== 001 cursor-agent skipped (local log reviewer) ===`**. Set **`AGENT_001_LOCAL_LOG_REVIEWER=0`** to restore **`cursor-agent`** for ordinary log-only noise too. **`cursor-agent`** still runs for **severe** signals, **`G001_UNTRACKED_ISSUES` > 0**, **`AGENT_LOG_REVIEWER_ALWAYS`**, **`AGENT_001_SKIP_PREFLIGHT`**, or **`AGENT_001_RUN_WHEN_GH_UNKNOWN`** when those gates apply.
  - **On by default** when **`scripts/agent-ollama-log-triage.sh`** can run (**`AGENT_001_OLLAMA_LOG_TRIAGE≠0`**): **default order** is **`ollama run`** first (**`OLLAMA_MODEL`** default **`Gemma4:latest`**), then **llama.cpp** OpenAI-compatible **`POST …/chat/completions`** (default **`http://127.0.0.1:8080/v1`**, **`Bonsai-8B.gguf`**) if Ollama is empty or missing. Set **`AGENT_001_LLAMA_CPP_FIRST=1`** for **llama.cpp first** (previous behavior). If the primary reply has no clear **`ESCALATE`** / **`SKIP`**, the script tries the **other** backend once before defaulting to escalate. The prompt asks for a **final line** with only **`SKIP`** or **`ESCALATE`**. The loop passes **`OLLAMA_MODEL`** into the triage script. **`OLLAMA_HOST`** defaults to **`http://127.0.0.1:11434`** only when **unset**. Set **`AGENT_001_LOG_TRIAGE_DEBUG=1`** for **stderr** from **`python3`** and **`ollama run`**. Triage is **available** if **`GET …/v1/models`** succeeds and **`python3`** exists, **or** **`ollama list`** shows ≥1 model (**`OLLAMA_HOST`** respected in **`agents2/pos-cursor-loop.sh`**). **`AGENT_001_SKIP_LLAMA_CPP=1`** uses **Ollama only**. Log triage runs only when **Docker heuristics** would trigger **001** and **there are zero untracked GitHub issues** (issues path unchanged - no missed **FEAT** from local LLM).
  - **Ollama model:** repo default for triage is **`Gemma4:latest`** (**`OLLAMA_MODEL`**). Other **`ollama list`** examples: **`qwen2.5:1.5b`**, **`nemotron-3-nano:4b`**, **`huihui_ai/granite3.2-abliterated:2b`** for speed; **`qwen3.5:4b`** / **`gemma3:latest`** for alternatives; **`qwen2.5-coder:latest`** only if you later add code-shaped local steps (heavier).
- **Possible future:** local model drafts **closing summaries** (**004**) or **commit messages** as text-only, then a thin shell step writes the file - still needs review for quality and safety.

**Docker / stack:** still start with repo-root **`./run.sh`** or **`./run.sh -dev`** - this script does **not** replace the POS application runner.

**Prompts:** steps **skip** if the corresponding markdown under **`agents2/`** (e.g. **`001-gh-reviewer.md`**, **`002-coder/CODER.md`**, **`020-test.md`**) is missing. Steps also skip if **`cursor-agent`** is missing (single commands); the **infinite loop** exits immediately if **`cursor-agent`** is not installed.

---

## Where files live in POS (target layout)

Prompt markdown and the orchestrator live under **`agents2/`**. Active task files live in **`agents2/tasks/`**; pipeline rules in **`agents2/TASKS-README.md`**.

```text
agents2/
  TASKS-README.md        # Live pipeline (statuses, archive); adapted from mac-stats agents/tasks/README.md
  pos-cursor-loop.sh     # Orchestrator (mac-stats-reviewer style); see section above
  001-gh-reviewer.md     # Role prompts (also 005/008/011/013/010/020/030/040-*.md)
  002-coder/
    CODER.md               # Adapt: implement under back/, front/; read docs/ first
  tasks/
    done/                  # Archived CLOSED-* tasks: done/YYYY/MM/DD/ (see done/README.md)
    inbox/                 # Optional: orchestrator-only queue (mac-stats-reviewer pattern)
  007-committer/
  # Optional role dirs / stamps as needed
```

**Prompt authoring:** Start from the markdown in `~/projects/mac-stats-reviewer/agents/` and replace paths (`~/projects/mac-stats` → this repo root), log locations (**Docker** and **`docs/error-investigation-workflow`**), and stack commands (**`docker compose`**, **`front/scripts/`**). Land adapted prompts under **`agents2/`**.

### Done archive layout (by calendar day)

Unlike a flat **`done/`** folder, POS keeps closed tasks under **`agents2/tasks/done/<YYYY>/<MM>/<DD>/`**. The full calendar date comes from the **`YYYYMMDD`** segment in the filename (e.g. `CLOSED-20260323-1200-slug.md` → **`done/2026/03/23/`**), so **one folder per day**: all tasks whose `CLOSED-` stamp uses that day are grouped together. Put the **actual finish / closure day** in `YYYYMMDD` when naming **`CLOSED-…`** files so the archive matches “work done that day.”

- **Closing reviewer** (or operator): after prepending the closing summary, run  
  **`./scripts/move-agent-task-to-done.sh agents2/tasks/CLOSED-….md`**  
  (script accepts the path you pass; legacy **`agents/tasks/…`** still works when the **`agents` → `agents2`** symlink is present). The move helper runs **`scripts/check-agent-partial-close.sh`** first: partial CLOSED tasks without **`Created follow-up: #NN`** are refused (#623 / #601 pattern; product recovery example #624).
- Details: **`agents2/TASKS-README.md`**, **`agents2/tasks/done/README.md`**

---

## Verification and long-running automation

- **Per task:** Tester follows **Testing instructions**; prefer scripts already listed in **`docs/testing.md`** and **`AGENTS.md`** (Puppeteer, `pytest` in container).
- **After substantive edits (including agent work):** Minimum smoke: HTTP 200 on app URL or **`npm run test:landing-version`** with **`BASE_URL`**; if Angular touched, check **`docker compose … logs --tail=80 front`** for compile errors (**`AGENTS.md`**).
- **Long-running pull + test loop (already in POS):** **`scripts/go-ahead-loop.sh`** - `git pull --rebase --autostash`, Docker **pytest**, **`npm run test:landing-version`**. Opt-in **`GO_AHEAD_LOOP=1`**. See **`docs/testing.md`** (section *Long-running smoke loop*). Run it from a **`development`** checkout so pulls match the integration branch. This is **not** a substitute for task-driven testing; it complements it like a release health cadence.

---

## Committer differences (POS vs mac-stats)

mac-stats-reviewer’s committer edits **`CHANGELOG.md`** and **`src-tauri/Cargo.toml`** in **mac-stats**. For POS:

- Update **`CHANGELOG.md`** under **`[Unreleased]`** (Keep a Changelog style).
- Version source: **`front/package.json`** and **`front/package-lock.json`** (see **`.cursor/rules/commit-changelog-version.mdc`**).
- **Does not rewrite** application source; **does** `git add` / commit coder output when ready.
- **Branch policy:** commit on **`development`**; **`git push origin development`**. Merge to **`master`** only per **Git branching and production** above - not on every committer run.
- **Issues:** after push, **`./scripts/link-commit-to-github-issues.sh`** (also invoked by the loop) comments on issues linked from **`agents2/tasks/`** files in the commit.

Optional: track last version bump time in **`agents2/007-committer/last-version-bump.txt`** if you want mac-stats-reviewer’s “at most twice a day” style cap.

---

## GitHub Issues integration (optional)

**Is it possible?** **Yes.** [Issues for this repo](https://github.com/satisfecho/pos/issues) can be updated from the agent workflow using the **GitHub REST API** or the **`gh` CLI**, as long as a credential with permission to read/write issues is available (see **Authentication** below). Issues do **not** have a built-in “WIP” field; use **labels** (and/or **GitHub Projects** “Status”) so each role can signal state in a consistent, machine-friendly way.

### Authentication (required for updates)

- **Fine-grained PAT** or **classic PAT** with **Issues** read/write on `satisfecho/pos`, **or** **`gh auth login`** on the machine running the agent.
- Expose to tools as **`GH_TOKEN`** / **`GITHUB_TOKEN`** (many tools accept either). **Never** commit tokens; use shell env, CI secrets, or local keychain via `gh`.
- In **GitHub Actions**, the default `GITHUB_TOKEN` can comment and label on the same repo when workflows are enabled.

**Agent host refresh (when `gh` returns 401):**

1. Check whether a stale env token is overriding keyring auth: `echo "GH=${GH_TOKEN:+set} GITHUB=${GITHUB_TOKEN:+set}"` then `gh api user -q .login`. Stale `GH_TOKEN` / `GITHUB_TOKEN` values override `gh auth login` and cause **HTTP 401**.
2. Prefer keyring: `unset GH_TOKEN GITHUB_TOKEN` then re-check `gh api user -q .login`. The loop already does this via `ensure_gh_auth_env` in **`agents2/pos-cursor-loop.sh`**.
3. If still failing: `gh auth login` (HTTPS, scopes including **repo** / Issues) or export a fresh scoped PAT as **`GH_TOKEN`** (do not commit it; do not paste into task files).
4. Smoke: `gh issue view NN --repo satisfecho/pos` and `gh issue comment NN --repo satisfecho/pos --body "…"`.

### Linking a task file to an issue

At the top of each task markdown (or immediately under the title), add a stable pointer:

```markdown
## GitHub
- **Issue:** https://github.com/satisfecho/pos/issues/NN
```

The **reviewer** uses the [issue list](https://github.com/satisfecho/pos/issues) as the **input backlog**. When they create the feature/task file, they record **`NN`** in that section (and optionally quote the issue title in the task body).

### Suggested labels (create once in the repo)

| Label | Meaning |
|--------|--------|
| **`agent:planned`** | Task file exists; scoped for implementation (reviewer handoff). |
| **`agent:wip`** | Coder or feature coder is implementing (rename task to **wip** in sync with this). |
| **`agent:testing`** | Tester is running **Testing instructions** (task in **testing**). |
| **`agent:untested`** | Implementation ready for tester (task **UNTESTED-**). |
| **`production-urgent`** | Issue may be merged to **`master`** immediately (bypasses normal daily batch only in the sense of *intent* - still follow tests/review). |
| **`security`** | Security fix; loop **009** may skip the 24h cadence after CLOSED (night window still applies). |
| **`security-police`** | Filed by **016**; also add **`security`**. Skip another 016 run while any such issue is open. |
| **`needs-human`** | Blocked on a **human** decision, copy, credentials, design choice, or review. Agents must **not** invent missing answers; skip coding until the label is removed (or the issue comment resolves the ask). Used by **013** empty-week blog asks and by any agent that hits an unresolvable product choice. |

Adjust names to taste (`status/planned`, etc.); keep them **documented here** so every agent uses the same set. Prefer **`needs-human`** (kebab-case) over phrases like “human needed”.

### Role → GitHub actions (recommended)

| Role | When | Update the issue |
|------|------|------------------|
| **Reviewer** (001 / planning) | After creating **`FEAT-…`** for issue **#NN** (never **`NEW-`** for GitHub) | Comment: link **`agents2/tasks/FEAT-…md`**; label **`agent:planned`**. Optionally remove **`agent:needs-triage`**. |
| **Coder** & **Feature coder** | When renaming task **new/feat → wip** | Add comment: “Implementation started”; **`agent:planned` → `agent:wip`** (remove planned, add wip). |
| **Tester** | When renaming **untested → testing** | Add comment: “Verification started” (commands/env if useful); **`agent:wip` → `agent:testing`**. |
| **Committer** (040) | After **`git push origin development`** for a commit that includes related task files | Comment via **`scripts/link-commit-to-github-issues.sh`** (commit link + subject); commit message should include **`Refs #NN`**. |
| **Closer** | After **Test report** is **PASS** and task is **closed**, before/after `move-agent-task-to-done.sh` | Comment: one-paragraph outcome + pointer to merged commit or PR if applicable; remove **`agent:testing`** / **`agent:wip`**. **Close the issue** if delivery is **complete**. If delivery is **partial** (first slice / remaining / follow-up / deferred): **create open GitHub follow-up issue(s)** first, comment **`Created follow-up: #NN`**, put the same in the Closing summary, then close or leave the parent open. **Refuse to archive/close** when partial and no linked open follow-up exists. Soft “should create follow-ups” wording is not enough (see #601 / #623). |

On **test failure** (**testing → wip**), the tester should comment on the issue with what failed and keep or restore **`agent:wip`** as appropriate.

### Example `gh` commands (run from any directory)

```bash
# Prefer: gh auth login  (or export GH_TOKEN from a local secret store)

gh issue list --repo satisfecho/pos --state open --limit 30

gh issue comment 50 --repo satisfecho/pos --body "Task file: agents2/tasks/FEAT-20260323-1030-order-tip.md - planned for implementation (feature queue)."

gh issue edit 50 --repo satisfecho/pos --add-label "agent:planned"

gh issue edit 50 --repo satisfecho/pos --remove-label "agent:planned" --add-label "agent:wip"
```

Equivalent **HTTP** calls are documented in [GitHub REST: Issues](https://docs.github.com/en/rest/issues/issues).

### Limits and expectations

- **Agents do not talk to GitHub by default** - prompts must instruct the agent to run **`gh`** or **`curl`** (with token), or a human performs the issue update alongside the task rename.
- **Rate limits** apply; batch comments sparingly.
- **Parent/child issues:** if one task maps to a **single** GitHub issue, keep a **1:1** link in the task file. If one issue spans multiple tasks, note that in comments and link each task file from the issue thread.

---

## What we are not copying blindly

| mac-stats-reviewer item | POS note |
|-------------------------|----------|
| **Hourly `launchd` commits** | Not required; POS uses explicit commits. |
| **Dual-repo workspace** (`mac-stats-agent-workspace.code-workspace`) | Single repo unless you split a `pos-reviewer` clone later. |
| **`cursor-agent < PROMPT.md`** | Use Cursor Chat/Agent with `agents2/.../*.md` open or pasted; CLI availability varies. |
| **`start-all-agents.sh` + per-agent inboxes** | Optional later; start with one **`agents2/tasks/`** folder and **`agents2/TASKS-README.md`**. |
| **Track A autoresearch / Ollama autopilot** | Separate infrastructure; document only in **`docs/agent-loop.md`** until you port or reference externally. |

---

## Autoresearch (optional reference)

mac-stats-reviewer’s **`agents/autoresearch/README.md`** describes **Track A**: mutate only `<!-- TRACK_A_AUTORESEARCH_* -->` blocks in agent markdown, judge/mutate loop, optional 24h runs. **POS does not include this harness.** If you add it, keep POS-specific suites (e.g. “tester must cite `BASE_URL` and Docker compose files”) and do not require cloud Ollama unless policy allows.

---

## Implementation checklist (for maintainers)

1. **`agents2/TASKS-README.md`** and **`agents2/tasks/done/README.md`** define the pipeline and **`done/YYYY/MM/DD/`** layout; use **`scripts/move-agent-task-to-done.sh`** when archiving (pass an **`agents2/tasks/CLOSED-…`** path).
2. **Prompts** ship in **`agents2/`** (role `.md` files and role dirs); refine them as needed.
3. **Link from** **`AGENTS.md`** or **`.cursor/rules`** - one line: “Multi-agent task workflow: **`docs/agent-loop.md`**.”
4. **Train the team** on task renames and **Testing instructions** / **Test report** format (mirror mac-stats-reviewer for consistency).
5. **`agents2/pos-cursor-loop.sh`** - orchestrator for **`cursor-agent`** (see **Agent loop script** above).
6. **Optional:** add **`agents2/start-all-agents.sh`**-style helpers only if you run multiple Cursor sessions regularly.

---

## Documentation ownership (docs + user handbook)

Keep **`docs/`**, **`ROADMAP.md`**, **`CHANGELOG.md`**, and the public handbook **`/manual-usuario`** (`front/public/manual-usuario/`) aligned with shipped behaviour. Tracking issue: **[#556](https://github.com/satisfecho/pos/issues/556)**.

| Who | Owns |
|-----|------|
| **Coder (002 / 010)** | **Writes** feature docs and handbook updates with the feature (user-visible staff/public UX). List paths in Testing instructions. |
| **Tester (020)** | **Gates** - FAIL if required docs/handbook checks in Testing instructions are missing or clearly stale. Does not author the handbook. |
| **Closer (030)** | Archives only - **not** a docs/handbook author. |
| **Committer (040)** | **`CHANGELOG.md`** / version - not full handbook chapters. |
| **008 enhancement reviewer** | **Weekly catch-up** for docs/ROADMAP/CHANGELOG **and** handbook (and optional Features pages) drift → small **`FEAT-0-*`**. |
| **015 code reviewer** | **Not** for handbook freshness - stay on security / bugs / dedupe. |
| **016 security police** | **Not** for handbook freshness - tenant/auth/payment bugs only; no public PoCs. |
| **013 weekly blog** | News digest from CHANGELOG - does not replace the handbook. |

**Rule:** Coder writes with the ship. Tester checks. **008** sweeps weekly. Do not put handbook authorship on the closer or on **015**.

Agent prompts that mirror this RACI: **`agents2/002-coder/CODER.md`**, **`agents2/010-feature-coder.md`**, **`agents2/020-test.md`**, **`agents2/008-enhancement-reviewer.md`** (findings template includes handbook / Features drift).

### Screenshots (layout + handbook)

When a ship **changes layout or a user-visible screen**, update the matching PNGs in **`docs/screenshots/`** and/or **`front/public/manual-usuario/img/`**, and refresh the handbook/doc caption so text matches the new UI. Capture guide: **`docs/screenshots/how-to-capture-screenshots-automatically.md`** (framing + privacy).

| Do | Do not |
|----|--------|
| Crop to the **relevant** panel/section with **~24-48px margin** so controls are not clipped | Ultra-tight crops that cut labels, buttons, or edges |
| Prefer ~**1200-1600px** wide product shots; section crops over whole-desktop dumps | Huge full-desktop captures that add empty chrome or unrelated side panels |
| Use **demo** data; redact secrets, real emails/phones, tax IDs, tokens, live PII | Ship screenshots that show production secrets or identifiable guest data |
| Replace stale handbook images when Waiter floor / orders / settings layout changes | Leave May-era (or older) shots that contradict the live UI |

Coder lists replaced image paths in Testing instructions. Tester spot-checks that new shots exist and are not obviously over-cropped or leaking secrets. **008** may queue a small **`FEAT-0-…-handbook-screenshots-…`** when layout drift is clear.

---

## Related POS documentation

- **`AGENTS.md`** - Docker, smoke tests, **`development` / `master`**, frontend log checks.
- **`.cursor/rules/git-development-branch-workflow.mdc`** - always-on branch and promotion rules for agents.
- **`ROADMAP.md`** - high-level shipped / next / deferred; refresh **~weekly** (checklist in that file) after CLOSED product batches or when **008** sees drift.
- **`docs/0032-github-issues-roadmap.md`** - Umbrella issues **#52-#54** and links (keep the #52 table aligned with `ROADMAP.md`).
- **`docs/testing.md`** - Puppeteer scripts, **`go-ahead-loop.sh`**.
- **`.cursor/rules/error-investigation-workflow.mdc`** - log order for incidents.
- **`.cursor/rules/commit-changelog-version.mdc`** - changelog and version bump when cutting work.
- Public handbook: **`/manual-usuario`** (`front/public/manual-usuario/`); process: section **Documentation ownership** above.

---

