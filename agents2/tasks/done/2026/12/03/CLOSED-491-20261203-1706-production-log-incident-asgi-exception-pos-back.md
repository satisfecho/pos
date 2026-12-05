---
## Closing summary (TOP)

- **What happened:** Auto-filed severe `asgi-exception` fingerprint on amvara9 (`pos-back`) was a stale Dec-1 combine-open-orders hit re-escalated by a 001 lookback bug, not a standing production regression.
- **What was done:** Confirmed only ASGI hit was the already-fixed #486 path; fixed `last_review_iso_utc` to use the latest stamp (`tail -1`), added rotate helper + docs, and a lookback regression script.
- **What was tested:** Stamp lookback and combine SlowAPI regressions PASS; 0 ASGI in 6h; health/landing 200 on `:14202`.
- **Why closed:** All tester criteria passed; false re-file with tooling hardened against repeats.
- **Closed at (UTC):** 2026-12-03 17:23
---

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

## Test report

1. **Date/time (UTC):** 2026-12-03 17:22:45Z start - 17:22:52Z end. Log window: `pos-back --since 6h` (ASGI scan) and `--since 10m` (smoke evidence).
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3); `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced).
3. **What was tested:** 001 stamp lookback regression; combine SlowAPI pytest; no fresh ASGI in 6h; health/landing smoke; optional `tail -1` + rotate script presence.
4. **Results:**
   - Stamp lookback regression: **PASS** - `./scripts/test-001-last-review-iso.sh` → `PASS: 001 last-review ISO uses latest stamp; rotate archives older lines` (exit 0).
   - Combine SlowAPI regression: **PASS** - `pytest tests/test_combine_table_open_orders.py -q` → `4 passed` in 2.32s (exit 0).
   - No fresh ASGI (6h): **PASS** - `docker logs pos-back --since 6h | grep -c 'Exception in ASGI'` → `0`.
   - Smoke health/landing: **PASS** - `GET /api/health` → 200; `GET /` → 200 on `:14202`.
   - Optional lookback wiring: **PASS** - `last_review_iso_utc` pipes through `tail -1` (not `head -1`); `scripts/rotate-001-time-of-last-review.sh` exists and is executable.
5. **Overall:** **PASS**
6. **Product owner feedback:** This was a stale Dec-1 ASGI fingerprint re-escalated by a lookback bug, not a standing production regression. The stamp fix and SlowAPI combine regression both hold; safe to close #491 as a false re-file with tooling hardened against repeats.
7. **URLs tested:**
   1. http://127.0.0.1:14202/api/health
   2. http://127.0.0.1:14202/
8. **Relevant log excerpts (last section):**
   ```
   ASGI_COUNT=0 (pos-back --since 6h, Exception in ASGI)
   INFO: ... "GET /health HTTP/1.1" 200 OK
   (pos-back --since 10m: access logs only; no Exception in ASGI / Internal Server Error)
   ```
