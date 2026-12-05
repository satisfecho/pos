---
## Closing summary (TOP)

- **What happened:** Auto-filed severe fingerprint `asgi-exception` on amvara9 ~87s after #492 closed, before cooldown was live on the filing host.
- **What was done:** Confirmed no standing ASGI/500 in a 6h window; verified #492 lookback/cooldown guards on `development`; documented false re-file in gap doc and CHANGELOG. No product handler change.
- **What was tested:** Cooldown/lookback and stamp scripts PASS; 6h ASGI/ISE counts 0/0; landing + health 200; related pytest 5 passed. Overall PASS.
- **Why closed:** All criteria passed - false re-file of #492 fingerprint; guards green; no standing failure.
- **Closed at (UTC):** 2026-12-03 17:44
---

# Production log incident: asgi-exception (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/493
- **493**

## Status
- **UNTESTED → TESTING → CLOSED** (tester 020, 2026-12-03T17:44:13Z) - overall **PASS**
- **WIP → UNTESTED** (coder 010, 2026-12-03T17:43:25Z)
- **Verdict:** False re-file after #492 (same fingerprint; no standing ASGI/500). Cooldown/lookback guards from #492 are present on `development` and regression-green. #493 opened ~87s after #492 closed, before that escalate script was live on the filing host (`amvara9`).

## Problem / goal
Auto-filed severe fingerprint **`asgi-exception`** on host `amvara9` (`pos-back`) at ~2026-12-03T17:35:37Z, minutes after **#492** closed. Goal: confirm whether `Exception in ASGI` / `Internal Server Error` is a **standing** failure, fix any real regression on **`development`**, or close as another false re-file if logs are clean.

Related prior work (do not blindly re-implement):
- Archived `CLOSED-492-20261203-1729-production-log-incident-asgi-exception-pos-back.md` (false re-file after #491; added lookback clamp + closed-fingerprint cooldown).
- Archived `CLOSED-491-20261203-1706-production-log-incident-asgi-exception-pos-back.md` (stale lookback / stamp bug).
- Archived `CLOSED-486-20261201-2216-asgi-exception-internal-server-pos-back.md` (SlowAPI / `combine-open-orders` 500).

Agent 001 check at ~2026-12-03T17:40Z:
- **`pos-back --since 6h`:** **0** `Exception in ASGI`, **0** `Internal Server Error`.
- Digest `Traceback` is a transient WatchFiles reload race (`Settings.db_pool_size` during pool settings work) that recovered on the next reload - not a standing request failure.
- HAProxy `POST /wp-admin/...` 404 is scanner noise - not a product incident.
- **`--since 48h`** still shows older ASGI/ISE lines outside the 6h window (likely why escalate re-filed when cooldown was not yet live on the host).

## High-level instructions for coder
- Re-check recent `pos-back` logs for fresh `Exception in ASGI` / `Internal Server Error` (and the failing route). Prefer a short window (e.g. 6h) plus health/landing smoke.
- Deduplicate against #486 / #491 / #492. If there is still **no** fresh ASGI/500, document false re-file evidence and move to tester so #493 can close cleanly.
- If cooldown / lookback from #492 is missing on the escalate host (amvara9 prod-ops), ensure those guards are present and verified (`AGENT_001_LOG_LOOKBACK_MAX_HOURS`, `AGENT_001_SEVERE_COOLDOWN_HOURS`, `scripts/test-001-severe-cooldown-lookback.sh`) so close cannot immediately re-open again.
- If a **new** standing failure exists, fix the handler / middleware path and add a regression test when feasible.
- Work on **`development`**. Do not paste raw production log blobs, PII, or secrets into commits or task files. Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

## What was done (010)
- Re-checked **amvara3** `pos-back`: **6h** = **0** `Exception in ASGI`, **0** `Internal Server Error`. Landing + `/api/health` via HAProxy **200**.
- **48h** still has one Dec-1 `combine-open-orders` 500 + ASGI pair (fixed under #486) - outside the short window; not a new regression.
- Recent `Traceback` lines are WatchFiles reload / uvicorn spawn noise; app recovers (`Application startup complete`).
- Confirmed #492/#493 timing: #492 closed `2026-12-03T17:34:12Z`, #493 created `2026-12-03T17:35:39Z` (~87s) - escalate race before cooldown was live on filing host.
- Verified guards on `development`: `AGENT_001_LOG_LOOKBACK_MAX_HOURS` / `AGENT_001_SEVERE_COOLDOWN_HOURS` in loop + escalate; `./scripts/test-001-severe-cooldown-lookback.sh` **PASS**; `./scripts/test-001-last-review-iso.sh` **PASS**.
- Live open-issue dedupe sees **#493** for fingerprint `asgi-exception`; closed cooldown query still sees **#492** within 48h.
- Related pytest `-k 'combine_open or db_pool'`: **5 passed**.
- Documented #493 in `docs/0099-prod-log-review-gap-password-reset.md` and CHANGELOG Unreleased. No product handler change (no standing failure).
- Could not SSH `amvara9` from this host (no DNS/ssh Host entry); guards ship via `development` for the next prod-ops pull.

## Testing instructions

1. **Severe cooldown / lookback regression (host, no Docker create):**
   ```bash
   ./scripts/test-001-severe-cooldown-lookback.sh
   ```
   Expect `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492)` (exit 0).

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

6. **Optional:** Confirm open #493 is the only open severe `asgi-exception` fingerprint; after close, escalate should print `ISSUE_COOLDOWN=493` (or prior closed twin) for 48h if a stale digest still matches.

## Test report

1. **Date/time (UTC):** start `2026-12-03T17:43:57Z`, end `2026-12-03T17:44:13Z`. Log window: `pos-back --since 6h` (and brief smoke).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `0da1bfe8b`.
3. **What was tested:** 001 severe cooldown/lookback script; 001 last-review ISO stamp script; 6h ASGI/ISE counts on `pos-back`; HAProxy landing + `/api/health`; related pytest `-k 'combine_open or db_pool'`; optional open-issue fingerprint for `asgi-exception`.
4. **Results:**
   - Cooldown/lookback script: **PASS** - `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492)` (exit 0).
   - Stamp lookback script: **PASS** - `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).
   - No fresh ASGI/ISE (6h): **PASS** - counts `0` / `0`.
   - Smoke landing + health: **PASS** - `200` / `200` on `http://127.0.0.1:14202/` and `/api/health`.
   - Related pytest: **PASS** - `5 passed, 706 deselected` (exit 0).
   - Optional open fingerprint: **PASS** - only open match is `#493` (`asgi-exception`).
5. **Overall:** **PASS**
6. **Product owner feedback:** #493 is a false re-file of the same fingerprint closed under #492 (~87s gap before cooldown was live on the filing host). Guards and related tests are green on `development`; there is no standing ASGI/500 in the 6h window. Safe to close #493 after archive; cooldown should cover stale digests once #493 is closed.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/` (landing smoke, HTTP 200)
   2. `http://127.0.0.1:14202/api/health` (health smoke, HTTP 200)
8. **Relevant log excerpts:**
   ```
   # scripts
   PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492)
   PASS: 001 last-review ISO uses latest stamp; rotate archives older lines
   # pos-back --since 6h
   ASGI:0
   ISE:0
   INFO:     Application startup complete.
   # pytest
   .....                                                                    [100%]
   5 passed, 706 deselected, 1 warning in 1.40s
   # smoke
   LANDING:200 HEALTH:200
   ```
