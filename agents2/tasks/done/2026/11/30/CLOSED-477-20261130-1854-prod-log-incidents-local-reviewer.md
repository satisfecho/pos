---
## Closing summary (TOP)

- **What happened:** Agent 001 could stamp-only and skip filing when production Docker logs showed standing ASGI / Internal Server incidents and the local log reviewer was on with an empty FEAT queue.
- **What was done:** Loop sets `G001_SEVERE_LOG_SIGNALS` for those patterns, keeps cursor-agent on the path, and `scripts/agent-001-escalate-severe-logs.sh` opens a deduped tracking issue; docs and CHANGELOG updated.
- **What was tested:** Retest PASS - bash syntax, noise skip, severe create/dedupe (#486 smoke closed), escalate-disabled, severe vs ordinary gate, docs/CHANGELOG.
- **Why closed:** All pass/fail criteria met on `development`.
- **Closed at (UTC):** 2026-12-01 01:36
---

# Fix 001 skipping production log incidents when local log reviewer is on

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/477
- **477**

## Status
- **CLOSED** - retest PASS on `development`
- **Started:** 2026-11-30T18:56:24Z
- **Resumed (coder):** 2026-12-01T01:32:00Z
- **Shipped to UNTESTED:** 2026-12-01T01:40:00Z
- **Tester started:** 2026-12-01T01:35:41Z
- **Tester finished:** 2026-12-01T01:36:06Z

## Problem / goal
On amvara9, Docker heuristics can set `G001_LOG_SIGNALS=1` (e.g. `Exception in ASGI` / `Internal Server Error`) while the FEAT queue is empty. Default `AGENT_001_LOCAL_LOG_REVIEWER` then skips `cursor-agent` and only stamps `001 local (no cursor-agent)` with **NEW: 0**, so standing production log incidents never become a GitHub issue or `NEW-`/`FEAT-` task until a human hits the broken flow.

Concrete gap: password-reset confirm 500 after `PUBLIC_APP_BASE_URL` was set (SlowAPI missing `response: Response`; same class as closed #425). The confirm path fix is already on development / patched on amvara9 - this issue is about the **agent loop gap**, not re-fixing that handler.

See `docs/0099-prod-log-review-gap-password-reset.md`.

## High-level instructions for coder
- Read #477 and `docs/0099-prod-log-review-gap-password-reset.md` for the failure mode and goal.
- Change the loop / 001 gating so **production** (or when log hits include ASGI 500 / Internal Server) still opens a tracking GitHub issue or `NEW-` task - do not silently skip when `G001_LOG_SIGNALS=1` and those patterns appear.
- Prefer a small, deterministic path (`gh issue create` and/or always run cursor-agent for that class of signal) over weakening untrusted-input rules or filing noise from scanner 404s / NG8107.
- Keep `AGENT_001_LOCAL_LOG_REVIEWER` useful for log-only noise on empty queues; narrow the skip so real standing ASGI/500 incidents are not dropped on the production host.
- Document the behavior in `docs/agent-loop.md` (and CHANGELOG) so operators know when 001 will escalate vs stamp-only.
- Work on **`development`**. Do not commit secrets. Do not paste raw prod log blobs with PII into task files or commits.

## Implementation summary
- Preflight sets **`G001_SEVERE_LOG_SIGNALS=1`** when Docker hits include `Exception in ASGI` or `Internal Server`.
- Local LLM triage **does not** clear severe flags.
- **`AGENT_001_LOCAL_LOG_REVIEWER`** skip applies only when severe is **0**.
- **`scripts/agent-001-escalate-severe-logs.sh`** opens a deduped tracking issue (`agent-log-incident: severe` + fingerprint); no raw log blobs. Disable with **`AGENT_001_SEVERE_LOG_ESCALATE=0`**.
- Docs: `docs/agent-loop.md`, `docs/0099-prod-log-review-gap-password-reset.md`; CHANGELOG `[Unreleased]`.
- **Coder note (2026-12-01):** Prior UNTESTED claim was lost to autoshelve (`wip/agent-host-autoshelve-20261130T1906Z`). Restored escalate script + loop/docs/CHANGELOG onto current `development`. Smoke escalate issue #485 closed after verify.

## Prior test report (FAIL - implementation missing)

1. **Date/time (UTC):** 2026-12-01T01:25:12Z start; 2026-12-01T01:25:50Z end. Log window N/A (no Docker product change under test).
2. **Environment:** branch `development` (synced with `origin/development`); local host checks only (bash/grep/docs). Compose N/A. `BASE_URL` N/A.
3. **What was tested:** Syntax of loop + escalate script; noise/severe escalate paths; `should_run_001_cursor_agent` severe gate; docs for escalate vs stamp-only; optional escalate-disabled.
4. **Results:** FAIL - escalate script missing; no `G001_SEVERE_LOG_SIGNALS` in loop; docs still described the gap only.
5. **Overall:** **FAIL** - see product owner feedback in prior tester comment on #477.

## Testing instructions

1. **Syntax:** From repo root, `bash -n agents2/pos-cursor-loop.sh` and `bash -n scripts/agent-001-escalate-severe-logs.sh` (both exit 0).
2. **Noise stays quiet:** Write a digest with only TS/NG/404 hits under the Docker section; run `bash scripts/agent-001-escalate-severe-logs.sh <digest>` → expect `SKIP=no-severe-pattern`.
3. **Severe escalate + dedupe:** Digest with `Exception in ASGI` and/or `Internal Server` under `--- pos-back ---`; first run creates or finds an open issue (`ISSUE_CREATED=` / `ISSUE_EXISTS=`); second run must print `ISSUE_EXISTS=<same>`. Close any smoke-created issue when done (do not leave test noise open).
4. **Gate:** With `G001_SEVERE_LOG_SIGNALS=1` and empty untracked queue, `should_run_001_cursor_agent` must allow cursor (local reviewer must not stamp-only). With severe=0 and only ordinary heuristics, local skip remains.
5. **Docs:** Confirm `docs/agent-loop.md` documents severe escalate vs local stamp-only, and `docs/0099-prod-log-review-gap-password-reset.md` describes the fix.
6. Optional: `AGENT_001_SEVERE_LOG_ESCALATE=0` → script prints `SKIP=escalate-disabled` (cursor path for severe still intended by the loop).

### Pass/fail criteria
- Script file exists and both bash `-n` checks pass.
- Noise digest → `SKIP=no-severe-pattern`; severe digest → create/exists then dedupe; disabled → `SKIP=escalate-disabled`.
- `should_run_001_cursor_agent` allows when severe=1 even with local reviewer on and empty untracked queue; still skips for ordinary log-only noise.
- Docs and CHANGELOG describe the shipped escalate path (not only the historical gap).

## Test report

1. **Date/time (UTC):** 2026-12-01T01:35:41Z start; 2026-12-01T01:36:06Z end. Log window N/A (agent-loop scripts/docs only; no product Docker change under test).
2. **Environment:** branch `development` (synced with `origin/development`); local host bash/`gh` checks. Compose N/A. `BASE_URL` N/A.
3. **What was tested:** Syntax of loop + escalate script; noise/severe escalate paths with loop-shaped digests; escalate-disabled; `should_run_001_cursor_agent` severe vs ordinary gate; docs/CHANGELOG for escalate vs stamp-only.
4. **Results:**
   - Syntax (`bash -n` loop + escalate script): **PASS** - both exit 0; `scripts/agent-001-escalate-severe-logs.sh` present.
   - Noise digest → `SKIP=no-severe-pattern`: **PASS** - TS/NG/404-only Docker section skipped.
   - Severe escalate create + dedupe: **PASS** - first run `ISSUE_CREATED=486`; second run `ISSUE_EXISTS=486`; smoke issue #486 closed after verify.
   - Escalate disabled: **PASS** - `AGENT_001_SEVERE_LOG_ESCALATE=0` → `SKIP=escalate-disabled`.
   - Gate severe=1 empty queue + local reviewer: **PASS** - `should_run_001_cursor_agent` allows.
   - Gate severe=0 ordinary noise + local reviewer: **PASS** - function skips (stamp-only path).
   - Docs + CHANGELOG: **PASS** - `docs/agent-loop.md` documents `G001_SEVERE_LOG_SIGNALS` / escalate script / local skip; `docs/0099-…` describes the fix; CHANGELOG Unreleased has 001 severe escalate (#477).
5. **Overall:** **PASS**
6. **Product owner feedback:** Standing ASGI / Internal Server hits now escalate to a deduped tracking issue and keep cursor-agent on the path even when the local log reviewer would otherwise stamp-only. Ordinary TS/NG/404 noise still stays quiet. Operators can turn off only the deterministic `gh issue create` with `AGENT_001_SEVERE_LOG_ESCALATE=0` without disabling the severe cursor path.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts (last section):** N/A for product containers. Script stdout evidence: `SKIP=no-severe-pattern`; `SKIP=escalate-disabled`; `ISSUE_CREATED=486`; `ISSUE_EXISTS=486`; gate ALLOW/SKIP as above.
