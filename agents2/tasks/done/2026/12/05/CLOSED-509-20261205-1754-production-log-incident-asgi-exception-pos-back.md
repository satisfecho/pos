---
## Closing summary (TOP)

- **What happened:** Auto-filed severe fingerprint `asgi-exception` on amvara9 just past the #493 cooldown (~48.1h) with no standing ASGI/500 on reachable hosts.
- **What was done:** Confirmed false re-file (clean short-window logs + health smoke); added agent-loop self-reexec so lookback/cooldown guards load without a manual restart; documented and extended guard regression scripts.
- **What was tested:** Cooldown/lookback/self-reexec and stamp ISO scripts PASS; 6h ASGI/ISE counts 0/0; landing + `/api/health` 200; related pytest 5 passed - overall **PASS**.
- **Why closed:** All criteria passed; false re-file with loop guard fix verified.
- **Closed at (UTC):** 2026-12-05 18:00
---

# Production log incident: asgi-exception (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/509
- **509**

## Status
- **UNTESTED → TESTING** (tester 020, 2026-12-05T17:58:12Z)
- **TESTING → CLOSED** (tester 020, 2026-12-05T17:58:27Z) - overall **PASS**
- **Verdict:** False re-file of fingerprint `asgi-exception` after #493 cooldown (~48.1h). No standing ASGI/500 on accessible host; root cause was a long-running orchestrator process still on pre-#491 lookback. Added loop self-reexec so lookback/cooldown guards load without a manual restart.

## Problem / goal
Auto-filed severe fingerprint **`asgi-exception`** on host `amvara9` (`pos-back`) at ~2026-12-05T17:48:56Z. Goal: confirm whether `Exception in ASGI` / `Internal Server Error` is a **standing** failure on the filing host, fix any real regression on **`development`**, or close as a false re-file if short-window logs are clean.

Related prior work (do not blindly re-implement):
- Archived `CLOSED-493-20261203-1740-production-log-incident-asgi-exception-pos-back.md` (false re-file after #492; cooldown not yet live on amvara9).
- Archived `CLOSED-492-20261203-1729-production-log-incident-asgi-exception-pos-back.md` (lookback clamp + closed-fingerprint cooldown).
- Archived `CLOSED-491-20261203-1706-production-log-incident-asgi-exception-pos-back.md` (stale lookback / stamp bug).
- Archived `CLOSED-486-20261201-2216-asgi-exception-internal-server-pos-back.md` (SlowAPI / `combine-open-orders` 500).

Agent 001 check at ~2026-12-05T17:54Z (this agent host / amvara3 stack):
- **`pos-back --since 6h` and `--since 24h`:** **0** `Exception in ASGI`, **0** `Internal Server Error`.
- Digest `Traceback` / front TS errors are historical mid-impl noise (kitchen dish-ready / pickup / QR / news already CLOSED today); last front window quiet; landing **200**.
- HAProxy scanner 404s (`wp-admin`, `.env`, etc.) are not product incidents.
- Filing host is **amvara9** - verify there if reachable; otherwise treat short-window clean local/dev logs + cooldown guards as the triage path used for #491-#493.

Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

## High-level instructions for coder
- Re-check recent `pos-back` logs for fresh `Exception in ASGI` / `Internal Server Error` (and the failing route). Prefer a short window (e.g. 6h) plus health/landing smoke. If amvara9 is reachable, prefer that host's logs for this fingerprint.
- Deduplicate against #486 / #491 / #492 / #493. If there is still **no** fresh ASGI/500, document false re-file evidence (cooldown / lookback / open-issue dedupe) and move to tester so #509 can close cleanly.
- Confirm cooldown / lookback guards remain present and green (`AGENT_001_LOG_LOOKBACK_MAX_HOURS`, `AGENT_001_SEVERE_COOLDOWN_HOURS`, `scripts/test-001-severe-cooldown-lookback.sh`, stamp ISO helpers) so close cannot immediately re-open again.
- If a **new** standing failure exists, fix the handler / middleware path and add a regression test when feasible.
- Work on **`development`**. Do not paste raw production log blobs, PII, or secrets into commits or task files.

## What was done (010)
- Re-checked **amvara3** `pos-back`: **6h / 24h / 48h / 72h** = **0** `Exception in ASGI`, **0** `Internal Server Error`. Landing + `/api/health` via HAProxy **200** (`127.0.0.1:14202`). Production `https://satisfecho.de/` + `/api/health` also **200**.
- Local 001 digest pos-back section: Traceback-only (no ASGI / Internal Server) - would not escalate from this host.
- Timing: #493 closed `2026-12-03T17:44:53Z`, #509 created `2026-12-05T17:48:58Z` (~48.1h - just past default cooldown).
- Digest on this host still showed `--since 2026-12-03T06:46:51Z` (~59h) despite on-disk 24h clamp; running loop pid started **2026-10-03** and still used pre-#491 first-stamp lookback in-process.
- SSH to amvara9 (`167.235.138.59:60022`) unavailable from this host (publickey denied / no Host entry).
- **Fix:** `agents2/pos-cursor-loop.sh` fingerprints itself and **re-execs** when the script changes (`AGENT_LOOP_SELF_REEXEC`, default on). Extended `scripts/test-001-severe-cooldown-lookback.sh`. Documented in `docs/0099-prod-log-review-gap-password-reset.md`, `docs/agent-loop.md`, CHANGELOG Unreleased.
- Related pytest `-k 'combine_open or db_pool'`: **5 passed**. Guard scripts **PASS**.
- No product handler change (no standing request failure on accessible hosts).

## Testing instructions

1. **Severe cooldown / lookback / self-reexec regression (host, no Docker create):**
   ```bash
   ./scripts/test-001-severe-cooldown-lookback.sh
   ```
   Expect `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509)` (exit 0).

2. **Stamp lookback regression:**
   ```bash
   ./scripts/test-001-last-review-iso.sh
   ```
   Expect `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).

3. **No fresh ASGI/ISE (short window):**
   ```bash
   docker logs --since 6h pos-back 2>&1 | grep -c 'Exception in ASGI' || true
   docker logs --since 6h pos-back 2>&1 | grep -c 'Internal Server Error' || true
   ```
   Expect **0** and **0**.

4. **Smoke (amvara3 HAProxy):**
   ```bash
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health
   ```
   Expect **200** / **200**.

5. **Related pytest (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python -m pytest -q --tb=no -k 'combine_open or db_pool'
   ```
   Expect all selected tests passed.

6. **Optional - loop reload:** After this change is on disk, either wait for the next cycle (self-reexec log line) or run `./scripts/start-pos-cursor-loop-background.sh --restart`. Next 001 digest should show `--since` within ~24h (not a days-old first stamp). On amvara9 prod-ops, restart the unit after pull so the same guard is live there.

## Test report

1. **Date/time (UTC):** start 2026-12-05T17:58:12Z, end 2026-12-05T17:58:27Z. Log window: `pos-back --since 6h` (and recent 30m access lines).
2. **Environment:** amvara3 stack via `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL`/`curl` host `http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** severe cooldown/lookback + loop self-reexec script; stamp ISO lookback script; no fresh ASGI/ISE in 6h; landing + `/api/health` smoke; related pytest (`combine_open or db_pool`). Optional loop restart not forced (self-reexec present on disk; running loop pid observed).
4. **Results:**
   - Cooldown/lookback/self-reexec script: **PASS** - `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509)` (exit 0).
   - Stamp lookback ISO script: **PASS** - `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).
   - Fresh ASGI/ISE (6h): **PASS** - counts `0` / `0`.
   - Smoke landing + health: **PASS** - HTTP `200` / `200`; health body `{"status":"ok"}`.
   - Related pytest: **PASS** - `5 passed, 727 deselected` (exit 0).
5. **Overall:** **PASS**
6. **Product owner feedback:** #509 is a false re-file of the same `asgi-exception` fingerprint just past the 48h cooldown, not a standing 500 on reachable hosts. Guard scripts and loop self-reexec look solid; no product handler change needed. Optional ops note remains: restart the amvara9 unit after pull so the new lookback loads there.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
8. **Relevant log excerpts:**
   - ASGI/ISE grep (6h): empty (0 matches).
   - `pos-back` near test window: `GET /health HTTP/1.1` 200 OK; access lines show `/docs` and `/health` 200 without ASGI exceptions.
   - Self-reexec present in `agents2/pos-cursor-loop.sh` (`AGENT_LOOP_SELF_REEXEC`, `loop_script_fingerprint`); running orchestrator pid observed (`bash .../agents2/pos-cursor-loop.sh`).
