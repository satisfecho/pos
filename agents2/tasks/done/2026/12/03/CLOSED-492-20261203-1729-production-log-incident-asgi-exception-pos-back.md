---
## Closing summary (TOP)

- **What happened:** Auto-filed severe fingerprint `asgi-exception` on pos-back reopened as #492 right after #491 closed, with no standing ASGI/500.
- **What was done:** Confirmed no fresh ASGI/ISE; hardened agent 001 with lookback max hours and closed-fingerprint cooldown plus regression coverage and docs.
- **What was tested:** Cooldown/lookback and stamp regressions PASS; combine + pool pytest 9 passed; ASGI/ISE 0/0 over 6h; health and landing 200.
- **Why closed:** All tester criteria passed; false re-file after #491 with reopen loop protections in place.
- **Closed at (UTC):** 2026-12-03 17:34
---

# Production log incident: asgi-exception (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/492
- **492**

## Status
- **implemented** (010 feature coder) - awaiting tester. 2026-12-03T17:33:00Z
- Verdict: **false re-file after #491** (no standing ASGI/500) + escalate **cooldown** + lookback **max hours** so close cannot immediately re-open.

## Problem / goal
Auto-filed severe log fingerprint **`asgi-exception`** on host `amvara9` (`pos-back`) at ~2026-12-03T17:25:27Z. Goal: confirm whether `Exception in ASGI` / `Internal Server Error` is still standing, and fix any real regression on **`development`**.

Related prior work (do not blindly re-implement):
- Archived `CLOSED-491-20261203-1706-production-log-incident-asgi-exception-pos-back.md` (same fingerprint; closed as stale Dec-1 combine-open-orders hit + 001 lookback bug fixed).
- Archived `CLOSED-486-20261201-2216-asgi-exception-internal-server-pos-back.md` (SlowAPI / `combine-open-orders` 500).

Agent 001 local check at ~2026-12-03T17:29Z: **0** `Exception in ASGI` and **0** `Internal Server Error` in `pos-back --since 6h`. Digest `Traceback` match was a transient WatchFiles reload race (`Settings.db_pool_size` during #490 pool work) that recovered on the next reload - not a standing request failure. HAProxy `POST /wp-admin/...` 404 is scanner noise.

## High-level instructions for coder
- Re-check recent `pos-back` logs for `Exception in ASGI` / `Internal Server Error` (and the failing route). Deduplicate against #486 / #491 if there is still no fresh ASGI hit.
- If a **new** standing failure exists, fix the handler / middleware path and add a regression test when feasible.
- If logs still show no current ASGI incident after a short verify window, document that in the task / issue and move to tester with clear "no repro / stale fingerprint / false re-file after #491" evidence so #492 can close cleanly.
- Work on **`development`**. Do not paste raw production log blobs, PII, or secrets into commits or task files. Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

## Implementation summary
- **No standing ASGI failure:** `pos-back --since 6h` has **0** `Exception in ASGI` and **0** `Internal Server Error`. Health/landing return **200** on `:14202`. Combine SlowAPI (#486) and DB pool (#490) regressions still pass.
- Digest `Traceback` was import-time WatchFiles reload during #490 Settings pool fields; Settings defines `db_pool_*` and the next reload succeeded.
- **Why #492 opened:** escalate only deduped **open** severe issues. Closing #491 cleared dedupe; a long lookback / Docker buffer with an old ASGI line (or prod-ops still on pre-#491 stamp logic) could re-file within minutes.
- **Hardening:**
  1. `AGENT_001_LOG_LOOKBACK_MAX_HOURS` (default **24**) clamps `docker logs --since` in `agents2/pos-cursor-loop.sh`.
  2. `AGENT_001_SEVERE_COOLDOWN_HOURS` (default **48**) in `scripts/agent-001-escalate-severe-logs.sh` skips re-create when a matching fingerprint was **closed** recently (`ISSUE_COOLDOWN=<n>`).
  3. Regression `scripts/test-001-severe-cooldown-lookback.sh`; docs in `docs/0099-…` and `docs/agent-loop.md`; CHANGELOG Unreleased.

## Testing instructions

1. **Severe cooldown / lookback regression (host, no Docker create):**
   ```bash
   ./scripts/test-001-severe-cooldown-lookback.sh
   ```
   Expect `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492)`.

2. **Stamp lookback regression still green:**
   ```bash
   ./scripts/test-001-last-review-iso.sh
   ```
   Expect `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines`.

3. **Combine + pool regressions (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_combine_table_open_orders.py tests/test_db_pool_config.py -q
   ```
   Expect 9 passed.

4. **No fresh ASGI in a short window:**
   ```bash
   docker logs pos-back --since 6h 2>&1 | grep -c 'Exception in ASGI' || true
   docker logs pos-back --since 6h 2>&1 | grep -c 'Internal Server Error' || true
   ```
   Expect `0` / `0`.

5. **Smoke:**
   ```bash
   curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:14202/api/health
   curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:14202/
   ```
   Expect `200` / `200` (amvara3 HAProxy; local often `4202`).

6. **Optional:** Confirm escalate Traceback-only digest prints `SKIP=no-severe-pattern`, and that `AGENT_001_LOG_LOOKBACK_MAX_HOURS` / `AGENT_001_SEVERE_COOLDOWN_HOURS` appear in loop help / escalate header.

## Test report

1. **Date/time (UTC):** start 2026-12-03T17:33:18Z, end 2026-12-03T17:33:30Z. Log window: `pos-back --since 6h` for ASGI/ISE counts; `--since 10m` for error grep (no ASGI/ISE matches).
2. **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202` (HAProxy). Containers up: pos-back, pos-front, pos-haproxy, pos-postgres, pos-redis, pos-ws-bridge.
3. **What was tested:** 001 severe cooldown + lookback clamp (#492); 001 last-review ISO stamp; combine-open-orders + db pool pytest; no fresh ASGI/ISE in 6h; health + landing smoke; optional Traceback-only escalate skip and loop help env docs.
4. **Results:**
   - Cooldown/lookback script: **PASS** - `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492)` (exit 0).
   - Last-review ISO: **PASS** - `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).
   - Combine + pool pytest: **PASS** - `9 passed` in 2.37s (`test_combine_table_open_orders.py`, `test_db_pool_config.py`).
   - No fresh ASGI / Internal Server Error (6h): **PASS** - counts `0` / `0`.
   - Smoke health + landing: **PASS** - `200` / `200` on `:14202`.
   - Optional Traceback-only escalate: **PASS** - `SKIP=no-severe-pattern` (exit 0).
   - Optional loop help / escalate header: **PASS** - both `AGENT_001_LOG_LOOKBACK_MAX_HOURS` and `AGENT_001_SEVERE_COOLDOWN_HOURS` documented in `pos-cursor-loop.sh --help` and escalate script header.
5. **Overall:** **PASS**
6. **Product owner feedback:** #492 was a false re-file after #491 closed; there is still no standing ASGI/500 on pos-back. The lookback clamp and closed-fingerprint cooldown regressions cover the reopen loop; combine SlowAPI and DB pool checks remain green. Safe to close the incident once the closer archives.
7. **URLs tested:**
   1. http://127.0.0.1:14202/api/health
   2. http://127.0.0.1:14202/
8. **Relevant log excerpts:**
   - `docker logs pos-back --since 6h | grep -c 'Exception in ASGI'` → `0`
   - `docker logs pos-back --since 6h | grep -c 'Internal Server Error'` → `0`
   - `curl …/api/health` → `{"status":"ok"}` with HTTP 200
   - pytest: `......... [100%] 9 passed, 1 warning`
   - escalate Traceback-only: `SKIP=no-severe-pattern`
