# Production log incident: asgi-exception (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/491
- **491**

## Status
- **implemented** (010 feature coder) - awaiting tester. 2026-12-03T17:20:00Z
- Verdict: **stale fingerprint** (dedupe #486) + **agent lookback bug fixed** so it cannot re-escalate.

## Problem / goal
Auto-filed severe log fingerprint **`asgi-exception`** on host `amvara9` (`pos-back`) at ~2026-12-03T16:55:00Z. Goal: confirm whether `Exception in ASGI` / `Internal Server Error` is still standing, and fix any real regression on **`development`**.

Related prior work (do not blindly re-implement): archived `CLOSED-486-20261201-2216-asgi-exception-internal-server-pos-back.md` (SlowAPI / `combine-open-orders` 500). Local Docker check at 001 time (~17:06Z) showed **no** fresh ASGI/500 in the last 5m; digest heuristics can include older windows.

## High-level instructions for coder
- Inspect recent `pos-back` logs for `Exception in ASGI` / `Internal Server Error` (and the failing route). Deduplicate against #486 if the only hit is the already-fixed `combine-open-orders` / SlowAPI path.
- If a **new** standing failure exists, fix the handler return path / middleware so SlowAPI (or callers) always get a proper Response; add a regression test when feasible.
- If logs show no current ASGI incident after a short verify window, document that in the task / issue and move to tester with clear "no repro / stale fingerprint" evidence so the issue can close cleanly.
- Work on **`development`**. Do not paste raw production log blobs, PII, or secrets into commits or task files. Gap context: `docs/0099-prod-log-review-gap-password-reset.md` (#477).

## Implementation summary
- **Only ASGI hit in Docker history** for this fingerprint was `POST /tables/1/combine-open-orders` **500** from **2026-12-01** (already fixed under **#486**). No `Exception in ASGI` in the last 6h; `/api/health` and landing return 200.
- Transient `Settings.db_pool_size` AttributeError during a WatchFiles reload for **#490** pool work was **import-time**, not a standing ASGI request failure; Settings now defines `db_pool_*` and the engine starts cleanly.
- **Root cause of re-file:** `last_review_iso_utc` in `agents2/pos-cursor-loop.sh` used the **first** line of the append-only 001 stamp (~2026-10-03), so `docker logs --since` kept matching the Dec-1 combine ASGI line forever.
- **Fix:** use the **latest** stamp ISO; add `scripts/rotate-001-time-of-last-review.sh` (called from 001 preflight / local stamp append); document in `docs/0099-…` and `docs/agent-loop.md`; regression `scripts/test-001-last-review-iso.sh`. Rotated the local ~20k-line stamp on this host (gitignored).

## Testing instructions

1. **Stamp lookback regression (host, no Docker):**
   ```bash
   ./scripts/test-001-last-review-iso.sh
   ```
   Expect `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines`.

2. **Combine SlowAPI regression still green (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_combine_table_open_orders.py -q
   ```
   Expect 4 passed (includes `test_combine_returns_response_under_slowapi_headers`).

3. **No fresh ASGI in a short window:**
   ```bash
   docker logs pos-back --since 6h 2>&1 | grep -c 'Exception in ASGI' || true
   ```
   Expect `0` (stale Dec-1 hit must not appear in this window).

4. **Smoke:**
   ```bash
   curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:14202/api/health
   curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:14202/
   ```
   Expect `200` / `200` (amvara3 HAProxy; local often `4202`).

5. **Optional:** Confirm `agents2/pos-cursor-loop.sh` `last_review_iso_utc` uses `tail -1` (not `head -1`) and that `scripts/rotate-001-time-of-last-review.sh` exists.
