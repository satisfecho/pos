# POS development on amvara3

Date: 2026-10-03  
Updated: 2026-11-30

**amvara3 is the POS development / full agent-loop host** (`development`). Production is **amvara9** (deploy from `master`; loop mode **`AGENT_LOOP_MODE=prod-ops`** = logs + alerting only). Do not treat tunix, machtnix, or garnix as the live POS lab stack unless that changes here.

## Browser

Open:

https://pos-dev.157.90.66.148.sslip.io/

The host HAProxy on amvara3 sends that name to the POS dev proxy. HTTP redirects to HTTPS. The certificate is Let's Encrypt.

`pos-dev.amvara.de` is not in DNS. The Joker API key in use cannot write the zone. `sslip.io` resolves to the amvara3 address, so no DNS change was required.

On the host itself: `http://127.0.0.1:14202/` (HAProxy container publish).

## Where it runs

| Item | Value |
| --- | --- |
| Host | **amvara3** (`157.90.66.148`) - **dev machine** |
| Production host | amvara9 / satisfecho.de (`master`) |
| Code | `/home/amvara/projects/pos` |
| Branch | `development` |
| Compose | `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml` |
| POS proxy | `127.0.0.1:14202` (not published on the public interface) |
| Host route | HAProxy backend `pos_dev` |
| Containers | `pos-front`, `pos-back`, `pos-haproxy`, `pos-postgres`, `pos-redis`, `pos-ws-bridge` |

`docker-compose.amvara3.yml` is only on the server. It is listed in `.git/info/exclude`. It publishes the POS HAProxy on `127.0.0.1:14202` and does not bind host ports 80 or 443.

`config.env` and `.secrets` are copies on the server. `API_URL` is `/api`. `WS_URL` is empty, so the browser uses the same host.

**Env file:** Use one file. `config.env` holds secrets (including `SMTP_*` and optional `SMTP_FALLBACK_*`). `.env` is a symlink to `config.env` (do not keep a separate conflicting `.env`, and do not leave an empty `.env` directory). See `docs/0098-smtp-fallback-and-env.md`.

**WebSocket / SECRET_KEY (#532):** `pos-back` signs `/api/ws-token` with `SECRET_KEY`; `pos-ws-bridge` verifies the same JWT. Always bring the stack up with the same `--env-file config.env` (as `run.sh` / agent compose wrappers do). Recreating only `ws-bridge` without that env file can leave the bridge on a placeholder or stale key while HTTP still works - staff live updates then fail with close code **1008**. The bridge also mounts `./config.env` read-only and prefers a non-placeholder file value when the process env is still `CHANGE_THIS…`. Check bridge `/health` JSON: `config.secret_key_is_placeholder` (and `status: degraded` when true). HTTP status stays 200 so HAProxy checks keep the backend up.

## Demo data

Tenant 1 is **Demo Restaurant**. It has tables T01-T10 and the demo products. Register on the site to join that tenant.

## Agent loop

The loop runs on amvara3 with **promote on** (`AGENT_PROMOTE=1`). Step **009** merges `development` → `master` only inside the night window (**02:00-05:00 Europe/Madrid**) when the ≥24h cadence is due. Persist host env in `tmp/pos-cursor-loop.env` (see `scripts/start-pos-cursor-loop-background.sh`). Details: [0113-amvara9-deploy-downtime-window.md](0113-amvara9-deploy-downtime-window.md).

| Item | Value |
| --- | --- |
| Process | `bash agents2/pos-cursor-loop.sh` (pid file below) |
| Log | `/home/amvara/projects/pos/tmp/pos-cursor-loop.log` |
| Pid file | `/home/amvara/projects/pos/tmp/pos-cursor-loop.pid` |
| Host env | `/home/amvara/projects/pos/tmp/pos-cursor-loop.env` (e.g. `AGENT_PROMOTE=1`) |
| Preflight digests | `/tmp/pos-agent-loop/` (e.g. `001-latest-context.txt`) |

**Not on the Mac laptop.** The local `tmp/pos-cursor-loop.log` on a developer notebook can be months stale. Treat amvara3 as the live agent host.

### Incident 2026-11-30 (afternoon) - CHANGELOG UU again (#476)

Symptom: Watchdog opened [#476](https://github.com/satisfecho/pos/issues/476) (`agent-loop-blocker: git-sync`). Stamp age ~6h; only `CHANGELOG.md` was `UU` again (upstream git-sync stamp Unreleased note vs local Angular 22 #459 line after autostash).

Fix: kept both Unreleased bullets, `git add CHANGELOG.md`, `./scripts/git-sync-development.sh` exit 0, cleared stale autostashes, stamp removed. Watchdog `git_sync_block=no`. Local Angular 22 / #459-#461 WIP still uncommitted on the host.

### Incident 2026-11-30 - CHANGELOG stash conflict blocked sync

Symptom: `git-sync-development.sh` wrote `tmp/agent-git-sync-blocked.txt` (`unmerged-before-pull`); only `CHANGELOG.md` was `UU` after a stash apply during pull (Angular 22 WIP on #459 vs upstream #458 note).

Fix: resolved conflict markers (kept Angular 22 Unreleased line + current #458 decision), `git add CHANGELOG.md`, `git pull --rebase --autostash origin development` to `21c44aeec`, removed the block stamp. Local Angular 22 WIP remains uncommitted on the host (expected until #459 finishes).

### Incident 2026-12-06 (~00:40 CET) - issues look stuck; autoshelve thrash

**Symptom:** ~12 open GitHub issues (`#512`-`#524`, plus parked `#468`) looked idle. Labels said `agent:wip` / `agent:planned` / `agent:untested`, but the live queue on amvara3 had almost no matching task files.

**Loop health:** Process **alive** (legacy `nohup`, not systemd). `git_sync_block=no`. `AGENT_PROMOTE=1` in `tmp/pos-cursor-loop.env`. Feature coder **was** running (e.g. `#516`, `#524`).

**Root cause:** Agents implemented work and left large dirty trees **uncommitted**. The next `git-sync-development.sh` hit the autoshelve threshold (~40 paths), pushed `wip/agent-host-autoshelve-20261205T*`, then **hard-reset** `development` to `origin/development`. That wiped FEAT/WIP/UNTESTED files and product changes from the worktree. Agents re-implemented the same issues; front briefly failed mid-edit (`FloorDecoration` / waiter TS errors). About **20** autoshelve branches were created that night.

**Why GitHub looked frozen:** Issue labels stayed on `agent:wip` while the task files lived only on autoshelve branches. Epics `#512` / `#519` are tracking-only. `#468` is correctly parked **waiting for human** (fiscal unlock).

**Fix applied 2026-12-06:**
1. Stopped the legacy loop.
2. Restored the tip autoshelve (`wip/agent-host-autoshelve-20261205T2337Z`) onto `development` and reattached missing UNTESTED/WIP shells from earlier shelves (`#513`-`#516`, `#518`, `#520`-`#522`, `#524`, FEAT `#517`).
3. Committed and pushed: `f6b5043ff` (*Recover agent autoshelve work…*).
4. Raised host thresholds in `tmp/pos-cursor-loop.env`: `AGENT_GIT_SYNC_AUTOSHELVE_THRESHOLD=80`, `AGENT_GIT_SYNC_AUTOSHELVE_CHANGELOG_MIN=35`.
5. Restarted the background loop.

**Hard rule (repeat):** Agents must **commit** (or finish via **007**) before the dirty path count approaches the autoshelve threshold. Prefer fewer parallel FEAT runs when the tree is already dirty. Do not treat “loop pid alive” as “issues are advancing”.

**Prevention shipped after this incident (on `development`):**
1. Autoshelve **restores** root task-queue markdown from the shelf branch after hard-reset; stamp `tmp/agent-autoshelve-last.txt`.
2. Loop runs **committer after each FEAT** (`AGENT_FEAT_COMMIT_AFTER=1`) and **skips more FEAT** when dirty paths stay ≥ `AGENT_FEAT_DIRT_GATE` (default 25).
3. Default autoshelve thresholds raised to **60** / **30** (`AGENT_GIT_SYNC_AUTOSHELVE_THRESHOLD` / `_CHANGELOG_MIN`). Host may set higher in `tmp/pos-cursor-loop.env`.
4. **010** / **040** prompts: one large FEAT at a time; commit UNTESTED work so sync cannot wipe the queue.
5. **Autoshelve branch prune:** `scripts/prune-agent-host-autoshelve-branches.sh` keeps the newest **2** `wip/agent-host-autoshelve-*` remotes (runs after each autoshelve and once per loop cycle). No matching remotes is success (exit **0**).

### Health check 2026-11-30 (~08:35 CET)

| Check | Result |
|-------|--------|
| Loop process | **Alive** (`bash agents2/pos-cursor-loop.sh`, pid ~57 days, legacy not systemd) |
| Git sync | **OK** after conflict fix (`git_sync_block=no`) |
| Dev app | Containers up; `http://127.0.0.1:14202` → 200 |
| Why issues looked idle | Sync was blocked for hours (CHANGELOG `UU`). Open issues already had `agent:planned` + `FEAT-*`, so **001** correctly reported zero *untracked* issues. Feature coding and tester steps were skipping on sync failure. |
| After fix | **010** running again; `#460` moved to `WIP-`; `#459` is `UNTESTED-`; FEAT queue still holds `#461`-`#468`. |
| Risk | ~100+ uncommitted Angular 22 files on the host can cause stash/CHANGELOG conflicts again until #459 is committed. |

**Hard rule - keep the agent worktree clean:** Do not leave multi-day uncommitted feature WIP on `/home/amvara/projects/pos`. That caused repeated `CHANGELOG.md` `UU` blocks (#476). Finish via committer, or shelve to a `wip/*` branch. On 2026-11-30 the Angular 22 / logo / offline cache WIP was committed to `development` (`8225d93d0`) so the tree is clean again.

**Conflict handling (in the loop):** `git-sync-development.sh` refuses pull when unmerged (non-CHANGELOG) and writes `tmp/agent-git-sync-blocked.txt`. The 5-minute watchdog (after `AGENT_GIT_SYNC_BLOCK_ALERT_MINUTES`, default 30) runs **`scripts/recover-agent-git-sync-block.sh`** first, then opens a GitHub issue only if recovery fails. Mitigations:

- `CHANGELOG.md`-only Unreleased conflicts: auto-park / auto-union (`scripts/git-sync-merge-changelog.py`; `AGENT_GIT_SYNC_CHANGELOG_AUTO=0` disables).
- Large dirty trees (≥40 non-stamp paths, or CHANGELOG dirty with ≥20 other paths): **auto-shelve** to `wip/agent-host-autoshelve-*`, push, hard-reset `development` to `origin/development` (`AGENT_GIT_SYNC_AUTOSHELVE=0` disables).
- Stale unmerged index: **`./scripts/recover-agent-git-sync-block.sh`** (abort merge/rebase, hard-reset tracked files, re-sync). Remote: `AGENT_GIT_SYNC_REMOTE_HOST=amvara9 AGENT_GIT_SYNC_REMOTE_PATH=/development/pos AGENT_GIT_SYNC_RETURN_BRANCH=master ./scripts/recover-agent-git-sync-block.sh`. Disable watchdog auto-recover with `AGENT_GIT_SYNC_AUTO_RECOVER=0`.

Do **not** invent new merge heuristics for arbitrary code conflicts beyond those rules. Path **`/development/pos`** is **amvara9** (production); coding agents live on **amvara3**.

**2026-11-30 fix:** The stamp used to rewrite `ts=` / mtime every failed sync, so the watchdog age never reached 30 minutes. Stamps now keep stable `first_ts=`; the watchdog ages from that.

### Incident 2026-11-21 - why GitHub issues were not picked up

Symptom: open issue [#447](https://github.com/satisfecho/pos/issues/447) (`FEAT: trabaja con nosotros`) stayed without `agent:planned` and without `agents2/tasks/FEAT-447-*.md`.

Root cause: the agent worktree on amvara3 had **unresolved git conflict markers** left from a failed `git pull --autostash` / stash apply (files: `docs/agent-loop.md`, `config.env.example`, `agents2/008-enhancement-reviewer/last-scan.json`). Conflict state dated ~2026-11-10.

Effect:

1. Every step that calls `git-sync-development.sh` failed with `Pulling is not possible because you have unmerged files`.
2. **001** (GitHub → `FEAT`) preflight still saw `UNTRACKED_IN_TASKS issue #447`, but the step **skipped invoke** after sync failure.
3. Feature coding / committer / etc. also skipped for the same reason.
4. The shell loop process itself stayed alive (pid ~48 days) and only slept 5 minutes between failed cycles - it was **stuck**, not dead.

Fix applied 2026-11-21: resolve conflicts (keep upstream hunks), drop conflicted/stale stashes, `git pull --rebase` to tip of `origin/development`. After that, sync succeeded again (008 ran). Next healthy **001** cycle (19:10 CET) created `agents2/tasks/FEAT-447-20261121-1811-trabaja-con-nosotros.md`.

`FEAT-388` was auto-**REJECTED** on 2026-11-21 after >30 days with no human reply (archived under `agents2/tasks/done/2026/11/21/`).

### Prevention (after 2026-11-21)

| Guard | What it does |
| --- | --- |
| `scripts/git-sync-development.sh` | Drops stamp-only local dirt before pull; on unmerged paths exits 2 and writes `tmp/agent-git-sync-blocked.txt` |
| `scripts/recover-agent-git-sync-block.sh` | Clears unmerged state and re-runs sync; supports `AGENT_GIT_SYNC_REMOTE_HOST` for amvara9 |
| `scripts/watchdog-pos-cursor-loop.sh` | If the block stamp is older than `AGENT_GIT_SYNC_BLOCK_ALERT_MINUTES` (default 30), auto-recovers then opens one GitHub issue only if still blocked (`agent-loop-blocker: git-sync`) |
| Cron / systemd install | Keep the 5-minute watchdog on the agent host so a live pid alone is not "healthy" |

On amvara3 (2026-11-21): root crontab runs the watchdog every 5 minutes:

`*/5 * * * * cd /home/amvara/projects/pos && ./scripts/watchdog-pos-cursor-loop.sh >>/home/amvara/projects/pos/tmp/pos-cursor-loop-watchdog.log 2>&1`

Do not treat "loop pid exists" as proof that issues are being queued. Check `./scripts/watchdog-pos-cursor-loop.sh --status` for `git_sync_block=`.

## Leave these alone

Host HAProxy also serves Redmine. Do not bind POS to ports 80 or 443. Reload HAProxy only after `haproxy -c` succeeds.
