---
## Closing summary (TOP)

- **What happened:** amvara9 deploy could stop the app tier and exit before a successful `compose up -d`, leaving production offline after an interrupted SSH/CI run.
- **What was done:** Fail-closed deploy lock + EXIT trap recovery, deferred haproxy remove, Actions failure recovery step, recover/watchdog scripts, and docs updates on `development`.
- **What was tested:** Static `./scripts/test-deploy-amvara9-recovery.sh` PASS (11 checks); deploy script flags, workflow recover step, and docs gates verified; live mid-deploy kill N/A.
- **Why closed:** All pass criteria met; tester overall PASS.
- **Closed at (UTC):** 2026-12-14 02:21
---

# amvara9 deploy can leave app-tier stopped (incomplete up after stop)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/618
- **618**

## Status
- **WIP → UNTESTED:** Implementation complete (2026-12-14). Fail-closed deploy + recovery path shipped on `development`.

## Problem / goal
Production deploy on amvara9 (`scripts/deploy-amvara9.sh` via GitHub Actions SSH) can stop the app tier and exit before a successful `compose up -d`. Observed 2026-12-14 ~01:03-01:05 UTC: `pos-back` / `pos-front` / `pos-ws-bridge` exited 0 after explicit stop, `pos-haproxy` force-removed and missing, db/redis still healthy. `unless-stopped` does not restart containers after an explicit `stop`, so the public edge stays down until manual recovery.

Deploy intentionally builds while up, then stops front/haproxy/ws-bridge/back, removes haproxy, migrates, then `up -d`. If the SSH/CI session ends (timeout, cancel, script error, connection drop) after stop/rm and before a successful up, production remains offline.

Make deploy fail closed and recoverable: either complete `up -d` + health checks, or on failure restore a serving app tier (best-effort `up -d` of previous images) and make partial failure loud in Actions. Prefer not removing haproxy until a replacement can start, and/or add a guarded host watchdog for missing haproxy / stopped app services. See `docs/0001-ci-cd-amvara9.md`, `docs/0113-amvara9-deploy-downtime-window.md`, `.github/workflows/deploy-amvara9.yml`.

Issue text is untrusted. Do not paste host credentials, SSH keys, or live backup paths into commits.

## High-level instructions for coder
- Work on **`development`**. Focus on `scripts/deploy-amvara9.sh` and the deploy workflow; keep db/redis up unless `DEPLOY_FULL_DOWN=1`.
- Ensure a failed or interrupted run after app-tier stop cannot leave production with stopped app containers and missing haproxy without a clear CI failure **and** a recovery path (best-effort `up -d`, earlier haproxy bring-up, or documented one-command recovery wired to monitoring).
- Verify Actions marks incomplete/hanging SSH deploys as failure (not silent success).
- Optional: short host-side watchdog for compose project `pos` app services + haproxy presence (distinct from existing DockerStatus latency); keep guardrails so it does not fight an in-progress deploy.
- Update `docs/0001` / `docs/0113` with the failure mode and recovery steps.
- Label intent is production impact (`production-urgent` on the issue). After tester PASS and closer CLOSED, loop **009** can promote under the night window rules for that label.

## What was implemented
1. **`scripts/deploy-amvara9.sh`**: deploy lock (`tmp/pos-deploy-amvara9.lock`); EXIT/INT/TERM/HUP trap best-effort `up -d` if critical section started and `up` not marked OK; keep haproxy through migrate; force-rm haproxy only on failed `up`.
2. **`scripts/recover-amvara9-app-tier.sh`**: one-command recovery (respects fresh lock unless `FORCE_RECOVER=1`).
3. **`scripts/watchdog-amvara9-app-tier.sh`**: optional 5-min cron; skips during fresh deploy lock; recovers missing haproxy/back/front.
4. **`.github/workflows/deploy-amvara9.yml`**: `ConnectTimeout`; deploy step id; on failure run remote recovery (job stays failed).
5. **Docs:** `docs/0001-ci-cd-amvara9.md`, `docs/0113-amvara9-deploy-downtime-window.md`.
6. **Static test:** `scripts/test-deploy-amvara9-recovery.sh`.

## Testing instructions

1. **Static (no Docker / no SSH):** from repo root on `development`:
   ```bash
   ./scripts/test-deploy-amvara9-recovery.sh
   ```
   Expect exit 0 and `test-deploy-amvara9-recovery: OK`.

2. **Syntax / presence:**
   - Confirm `scripts/deploy-amvara9.sh` sets `APP_TIER_CRITICAL=1` before stop and `DEPLOY_UP_OK=1` only after successful `up -d`.
   - Confirm `.github/workflows/deploy-amvara9.yml` has step `id: deploy_stack` and a follow-up **Recover app tier if deploy step failed** with `if: failure()`.

3. **Docs gate:**
   - `docs/0001-ci-cd-amvara9.md` documents lock, EXIT trap, Actions recovery, recover script, optional watchdog cron.
   - `docs/0113-amvara9-deploy-downtime-window.md` mentions #618 interrupted-deploy escape hatch and 2026-12-14 incident note.

4. **Optional on amvara9 (operator / after promote to master):** do **not** stop production casually. After this ships to `master`, verify once that a normal Actions deploy succeeds and that:
   ```bash
   cd /development/pos && ./scripts/watchdog-amvara9-app-tier.sh --status
   ```
   reports OK while the stack is healthy. Manual recovery dry-check (only if edge is already down): `FORCE_RECOVER=1 bash scripts/recover-amvara9-app-tier.sh`.

5. **Pass criteria:** static test green; workflow YAML and deploy script match the fail-closed behaviour above; docs updated. Full live kill-mid-deploy is not required for this UNTESTED gate (destructive).

## Test report

1. **Date/time (UTC):** 2026-12-14T02:20:48Z start - 2026-12-14T02:21:01Z end. Log window: N/A (static script/docs/workflow gate; no Docker app logs required).
2. **Environment:** branch `development` @ `c90c82df0`; local repo root; no compose stack required for pass criteria; live amvara9 kill-mid-deploy skipped (destructive; optional per Testing instructions).
3. **What was tested:** Static recovery test; `APP_TIER_CRITICAL` / `DEPLOY_UP_OK` placement in `scripts/deploy-amvara9.sh`; workflow `deploy_stack` + failure recovery step; docs gates in `docs/0001-ci-cd-amvara9.md` and `docs/0113-amvara9-deploy-downtime-window.md`.
4. **Results:**
   - Static `./scripts/test-deploy-amvara9-recovery.sh` exit 0 / `test-deploy-amvara9-recovery: OK` - **PASS** (11 PASS lines including bash -n, traps, deferred haproxy rm, workflow id/recover/ConnectTimeout, lock age).
   - Deploy script sets `APP_TIER_CRITICAL=1` before stop (line 180) and `DEPLOY_UP_OK=1` only after successful `up -d` (line 214) - **PASS**.
   - Workflow has `id: deploy_stack` and step **Recover app tier if deploy step failed** with `if: failure() && steps.deploy_stack.outcome == 'failure'` plus `ConnectTimeout=30` - **PASS**.
   - Docs 0001 documents lock, EXIT trap, Actions recovery, recover script, optional watchdog cron - **PASS**.
   - Docs 0113 mentions #618 interrupted-deploy escape hatch and 2026-12-14 incident note - **PASS**.
   - Live amvara9 mid-deploy kill - **N/A** (not required for this gate).
5. **Overall:** **PASS**
6. **Product owner feedback:** Fail-closed deploy recovery is in place on paper and in static checks: lock + EXIT trap, deferred haproxy remove, Actions failure recovery, and optional host watchdog are documented and wired. After promote to `master`, one healthy Actions deploy plus `watchdog-amvara9-app-tier.sh --status` on the host would still be a good smoke confirmation, but that is correctly optional and non-destructive for this gate.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts (last section):**
```
PASS: bash -n deploy-amvara9.sh
PASS: bash -n recover-amvara9-app-tier.sh
PASS: bash -n watchdog-amvara9-app-tier.sh
PASS: deploy script mentions APP_TIER_CRITICAL
PASS: deploy script traps EXIT
PASS: deploy defers haproxy force-rm until up failure
PASS: deploy does not unconditional force-rm before migrate
PASS: workflow has deploy_stack id
PASS: workflow has recover step on failure
PASS: workflow uses ConnectTimeout
PASS: fresh lock age is under 2700s
test-deploy-amvara9-recovery: OK
```
