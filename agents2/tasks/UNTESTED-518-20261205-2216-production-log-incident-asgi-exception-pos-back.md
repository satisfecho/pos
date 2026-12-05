# Production log incident: asgi-exception+internal-server (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/518
- **518**

## Status
- **FEAT → WIP** (010 feature coder, 2026-12-05T22:17:51Z)
- **WIP → UNTESTED** (010 feature coder, 2026-12-05T22:20:00Z)
- **Verdict:** False re-file. No standing ASGI/500 on accessible host. Root cause: exact-fingerprint cooldown did not treat `asgi-exception` (#509) and `asgi-exception+internal-server` (#518) as one family (~4h after #509 closed).

## Problem / goal
Severe Docker log fingerprint **`asgi-exception+internal-server`** was auto-filed for **`pos-back`** on host **`amvara9`** (~2026-12-05T22:02:58Z). Confirm whether `Exception in ASGI` / `Internal Server Error` is a **standing** failure on the filing host, fix any real regression on **`development`**, or close as a false re-file if short-window logs are clean.

Related prior work (do not blindly re-implement):
- Archived `CLOSED-509-20261205-1754-production-log-incident-asgi-exception-pos-back.md` (false re-file after cooldown; loop self-reexec for lookback guards).
- Archived `CLOSED-493` / `CLOSED-492` / `CLOSED-491` / `CLOSED-486` (cooldown/lookback guards; SlowAPI / combine-open-orders 500).

Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

## High-level instructions for coder
- Re-check recent `pos-back` logs for fresh `Exception in ASGI` / `Internal Server Error` (and the failing route). Prefer a short window (e.g. 6h) plus health/landing smoke. If amvara9 is reachable, prefer that host's logs for this fingerprint.
- Deduplicate against #509 / #493 / #492 / #491 / #486. If there is still **no** fresh ASGI/500, document false re-file evidence (cooldown / lookback / open-issue dedupe) and move to tester so #518 can close cleanly.
- Confirm cooldown / lookback / self-reexec guards remain present and green (`AGENT_001_LOG_LOOKBACK_MAX_HOURS`, `AGENT_001_SEVERE_COOLDOWN_HOURS`, `scripts/test-001-severe-cooldown-lookback.sh`).
- If a **new** standing failure exists, fix the handler / middleware path and add a regression test when feasible.
- Work on **`development`**. Do not paste raw production log blobs, PII, or secrets into commits or task files.

## What was done (010)
- Re-checked **amvara3** `pos-back`: **6h / 24h / 48h** = **0** `Exception in ASGI`, **0** `Internal Server Error`. Landing + `/api/health` via HAProxy **200** (`127.0.0.1:14202`). Production `https://satisfecho.de/api/health` **200**.
- Local 001 digest (`2026-12-05T22:15:08Z`) pos-back section: no severe ASGI/ISE matches in sampled window (`G001_SEVERE_LOG_SIGNALS=0` on this host).
- Timing: #509 closed `2026-12-05T18:00:15Z` with fingerprint `asgi-exception`; #518 created `2026-12-05T22:03:00Z` with `asgi-exception+internal-server` (~4h later). Exact-string cooldown on #509 did not apply; older exact twin #486 was past 48h.
- SSH to amvara9 unavailable from this host (no Host entry / publickey denied on known IP).
- **Fix:** `scripts/agent-001-escalate-severe-logs.sh` open-issue dedupe + closed cooldown match the **ASGI / Internal Server family** (`asgi-exception`, `internal-server`, `asgi-exception+internal-server`). Extended `scripts/test-001-severe-cooldown-lookback.sh`. Documented in `docs/0099-prod-log-review-gap-password-reset.md`, `docs/agent-loop.md`, CHANGELOG Unreleased.
- Dry-run escalate with both patterns → `ISSUE_EXISTS=518` (family match). Live closed-family query within 48h includes #509.
- Related pytest `-k 'combine_open or db_pool'`: **5 passed**. Guard scripts **PASS**.
- No product handler change (no standing request failure on accessible hosts).
- Note: accidental dry-run create #525 during a broken jq draft was closed as not planned (not a real incident).

## Testing instructions

1. **Severe cooldown / lookback / self-reexec / related ASGI family regression (host, no Docker create):**
   ```bash
   ./scripts/test-001-severe-cooldown-lookback.sh
   ```
   Expect `PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509) + related ASGI family cooldown (#518)` (exit 0).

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

6. **Optional - family cooldown dry-run:** With #518 still open (or after close, within 48h of #509/#518), a severe digest containing both `Exception in ASGI` and `Internal Server` should print `ISSUE_EXISTS=<n>` or `ISSUE_COOLDOWN=<n>`, never a new create for a sibling fingerprint.
