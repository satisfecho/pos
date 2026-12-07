# Why password-reset confirm 500 was not caught by the agent

Date: 2026-11-30

## What failed

After `PUBLIC_APP_BASE_URL` was set on amvara9, `POST /password-reset/confirm` returned **500**. SlowAPI required a `response: Response` argument on the rate-limited sync handler. The UI showed a generic “reset failed”.

## Why it showed up today

1. **Earlier:** `PUBLIC_APP_BASE_URL` was empty. Request returned **503** (“public app URL is not configured”). Clients never reached **confirm**, so the SlowAPI bug stayed latent.
2. **Today:** Request started working (email sent). Confirm was exercised and the latent 500 appeared.
3. Same SlowAPI class was already fixed for payment intents (**#425**, 2026-10). Password-reset confirm was a leftover footgun.

## Why the log-review agent did not raise it first

- **001** reads **local** Docker logs on the host that runs the loop (`pos-back`, `pos-front`, …).
- amvara9 runs the loop and **did** see log heuristics (`G001_LOG_SIGNALS=1`).
- Default **`AGENT_001_LOCAL_LOG_REVIEWER=1`**: when the GitHub FEAT queue is empty, **001 skips `cursor-agent`** and does **not** open a NEW/FEAT issue from logs alone. Stamps show `001 local (no cursor-agent)` with **NEW: 0**.
- So production ASGI 500 lines can sit in Docker logs without a GitHub issue until a human hits the flow.

## Follow-up / fix (#477)

Tracking issue: [#477](https://github.com/satisfecho/pos/issues/477).

**Fixed in the agent loop:** when Docker heuristics include **`Exception in ASGI`** or **`Internal Server`**, preflight sets **`G001_SEVERE_LOG_SIGNALS=1`**. That path:

1. Is **not** cleared by local LLM triage.
2. **Bypasses** **`AGENT_001_LOCAL_LOG_REVIEWER`** (cursor-agent still runs).
3. Runs **`scripts/agent-001-escalate-severe-logs.sh`** (unless **`AGENT_001_SEVERE_LOG_ESCALATE=0`**) to open a deduped tracking GitHub issue without pasting raw log blobs.

Ordinary noise (TS/NG, scanner 404s) still uses the stamp-only local reviewer path when the FEAT queue is empty. See **`docs/agent-loop.md`**.

## Stale ASGI fingerprint / lookback (#491)

`agents2/001-gh-reviewer/time-of-last-review.txt` is append-only. Preflight used to take **`docker logs --since`** from the **first** stamp line, so a months-old ISO (e.g. 2026-10-03) kept matching the already-fixed **`combine-open-orders`** ASGI 500 from **#486** and re-opened severe incidents (`asgi-exception`).

**Fix:** `last_review_iso_utc` in **`agents2/pos-cursor-loop.sh`** now uses the **latest** stamp ISO; **`scripts/rotate-001-time-of-last-review.sh`** caps the active stamp (archive older lines), same idea as 008.

## False re-file after close (#492 / #493)

Closing a severe fingerprint issue clears open-issue dedupe. If Docker still holds an old **`Exception in ASGI`** line (or prod-ops still had a long lookback), escalate could open a new issue minutes later (e.g. **#492** right after **#491**).

**#493** opened ~87s after **#492** closed (same fingerprint, host `amvara9`), before the cooldown commit was live on the escalate host. Treat as the same false-refile class: no standing ASGI/500 in a short lookback; only the older Dec-1 `combine-open-orders` hit outside the window.

**Additional guards:**

1. **`AGENT_001_LOG_LOOKBACK_MAX_HOURS`** (default **24**): clamp `docker logs --since` so a stale stamp cannot scan months of buffer.
2. **`AGENT_001_SEVERE_COOLDOWN_HOURS`** (default **48**): escalate skips re-create when a matching `agent-log-incident: severe` fingerprint was **closed** within that window (`ISSUE_COOLDOWN=<n>`).

Ordinary **`Traceback`** from WatchFiles reload races (import-time, recovered on next reload) is **not** a severe signal unless the digest also contains **`Exception in ASGI`** / **`Internal Server`**. Regression: `scripts/test-001-severe-cooldown-lookback.sh`.

## Stale long-running loop process (#509)

**#509** re-opened fingerprint `asgi-exception` on host `amvara9` ~48.1h after **#493** closed (just past the default 48h cooldown). On the coding host, short-window `pos-back` logs were clean (0 ASGI / 0 Internal Server in 6h-72h), landing + health 200, and the local 001 digest only showed a bare `Traceback` (not severe). SSH to amvara9 was unavailable from the coding host.

Root cause class: the orchestrator **`while true`** loads bash functions once. A process started before **#491/#492** can keep using **first-stamp** lookback (no 24h clamp) even though the fixed script is on disk. After cooldown expires, that stale lookback can match old ASGI lines and escalate again.

**Guard:** `agents2/pos-cursor-loop.sh` fingerprints itself (inode/size/mtime) and **`exec`s** a fresh process when the file changes (`AGENT_LOOP_SELF_REEXEC=0` disables). Operators can also **`./scripts/start-pos-cursor-loop-background.sh --restart`** or `systemctl restart pos-cursor-loop`. Confirm digests show `--since` within **`AGENT_001_LOG_LOOKBACK_MAX_HOURS`** (default 24).

## Related ASGI / Internal Server fingerprint family (#518)

Severe escalate builds a fingerprint from sorted class tags: `asgi-exception`, `internal-server`, or both joined as `asgi-exception+internal-server`. Exact-string open-issue dedupe and closed cooldown treated those as different keys.

**#518** opened ~4h after **#509** closed (`asgi-exception`) with sibling fingerprint `asgi-exception+internal-server` on host `amvara9`. Accessible-host short windows showed **0** ASGI / **0** Internal Server; landing and health were **200**. Same false-refile class as #492/#493/#509, but the cooldown on #509 did not apply because the fingerprint string differed.

**Guard:** `scripts/agent-001-escalate-severe-logs.sh` treats the three ASGI/ISE fingerprints as one family for open-issue dedupe and closed cooldown (`ISSUE_EXISTS` / `ISSUE_COOLDOWN`). Regression: `scripts/test-001-severe-cooldown-lookback.sh` (PASS line includes related ASGI family cooldown #518).
