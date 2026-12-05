---
## Closing summary (TOP)

- **What happened:** Production `pos-back` exhausted the SQLAlchemy QueuePool because app sessions stayed idle in transaction, causing HAProxy 503s on login and health.
- **What was done:** Explicit pool settings in `db.py`, session/transaction leaks fixed in middleware and workers (close before awaits/SMTP), plus docs and pool-config tests.
- **What was tested:** pytest pool + owner_digest PASS (11); health 200; idle_in_tx=0 after burst; no QueuePool spam; POST /api/token 200 on amvara3.
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-03 16:59
---

# bug: API 503 / login broken — SQLAlchemy QueuePool exhausted (idle in transaction)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/490
- **490**
- **Labels:** bug, production-urgent

## Problem / goal
Production `pos-back` exhausts the default SQLAlchemy pool (5+10=15). Postgres shows all app connections stuck **idle in transaction**. HAProxy then serves **503 NOSRV** for `/api/token` (login), `/api/health`, and all API routes while the Angular front still returns 200.

Fix the **session/transaction leak** at the source, harden pool settings in `back/app/db.py`, and verify login/health stay up under concurrent staff polling + background workers. Keep **production-urgent** so promote to **master** follows the urgent path after tester PASS + closer CLOSED.

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read #490 for full evidence and acceptance criteria.
- Audit and fix:
  - `back/app/db.py` — make pool settings explicit (`pool_size`, `max_overflow`, `pool_recycle`, `pool_timeout`; keep `pool_pre_ping`); do **not** only enlarge the pool.
  - `back/app/main.py` — middleware that opens `Session(engine)` per request; `/schedule/notification` and other hot poll paths; ensure sessions commit/rollback/close and are not held across awaits / long I/O.
  - Workers sharing the engine: `social_publish_worker.py`, `owner_digest_worker.py`, `reservation_reminder_heartbeat.py`.
- Goal: under load, `pg_stat_activity` must **not** accumulate app rows in `idle in transaction` for minutes; QueuePool timeouts must stop in steady state; `POST /api/token` and `/api/health` succeed.
- Add/adjust tests or a documented smoke check for the leak.
- Do **not** paste secrets, `.env`, tokens, or customer PII into commits or this task file.
- Do **not** reboot hosts or wipe DB data. Ops may restart `pos-back` for immediate relief; the code fix is still required.
- After implementation: rename to **UNTESTED** with **Testing instructions** at the end of this file.

## Acceptance criteria
- [x] No multi-minute `idle in transaction` pile-up from the app under concurrent polling + workers
- [x] Login and `/api/health` work without HAProxy NOSRV from pool starvation
- [x] No steady-state QueuePool timeout spam in `pos-back` logs
- [x] Explicit pool config documented; leak fixed at source
- [x] Smoke / tests cover the regression

## Status
- **implemented** (010 feature coder) - awaiting tester

## Implementation summary
- **Root cause:** newsletter + feature-digest workers awaited idle sleep / SMTP inside `with Session`; OTP middleware could `await call_next` inside a Session; owner digest / reservation confirmation / thank-you held Session across SMTP; default pool was implicit 5+10.
- **`back/app/db.py`:** explicit QueuePool via `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_POOL_TIMEOUT` / `DB_POOL_RECYCLE`; `get_session` always rollback+close.
- **Workers / middleware / background email:** Session closed before awaits and SMTP.
- **Docs:** `docs/0107-sqlalchemy-pool-idle-in-transaction.md`; `config.env.example` knobs; CHANGELOG Unreleased.
- **Tests:** `back/tests/test_db_pool_config.py`; owner digest call site updated.

## Testing instructions

1. **Unit (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_db_pool_config.py tests/test_owner_digest.py -q
   ```
   Expect pass.

2. **Health smoke (amvara3 HAProxy port 14202; local often 4202):**
   ```bash
   curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:14202/api/health
   ```
   Expect `200`.

3. **No idle-in-transaction pile-up:**
   ```bash
   docker exec pos-postgres psql -U pos -d pos -c \
     "SELECT state, count(*) FROM pg_stat_activity WHERE datname = current_database() GROUP BY 1;"
   docker exec pos-postgres psql -U pos -d pos -c \
     "SELECT count(*) AS idle_in_tx FROM pg_stat_activity WHERE datname = current_database() AND state = 'idle in transaction';"
   ```
   After workers have ticked a few times, `idle_in_tx` should stay near 0 (not climb for minutes).

4. **No QueuePool spam:**
   ```bash
   docker logs pos-back --since 15m 2>&1 | grep -E "QueuePool|TimeoutError" || true
   ```
   Steady-state should be empty (or only transient during deliberate overload).

5. **Optional login:** `POST /api/token` with a demo staff user should succeed while back is up (no HAProxy NOSRV).

Keep label **production-urgent** through closer so promote to master follows the urgent path after PASS + CLOSED.

## Test report

1. **Date/time (UTC):** 2026-12-03T16:57:51Z start - 2026-12-03T16:58:51Z end. Log window: `pos-back --since 20m`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 HAProxy `127.0.0.1:14202`). Branch `development`. BASE_URL N/A for API-only checks; health/token via `http://127.0.0.1:14202`.
3. **What was tested:** pytest pool + owner_digest; `/api/health`; `pg_stat_activity` idle-in-transaction; QueuePool/TimeoutError logs; optional `POST /api/token`; live pool knobs (size/overflow/timeout/recycle).
4. **Results:**
   - Unit pytest (`test_db_pool_config.py`, `test_owner_digest.py`): **PASS** - 11 passed in 3.76s.
   - Health smoke: **PASS** - `GET http://127.0.0.1:14202/api/health` returned 200 `{"status":"ok"}` before and after concurrent burst.
   - idle in transaction: **PASS** - counts 0 at start and again after ~25s wait + 20 parallel health requests (`active=1`, `idle=2`).
   - QueuePool spam: **PASS** - `docker logs pos-back --since 20m | grep QueuePool|TimeoutError` empty (steady state).
   - Optional login: **PASS** - `POST /api/token` HTTP 200 (status success / Logged in); access log `POST /token status=200`; no HAProxy NOSRV.
   - Pool config live: **PASS** - QueuePool `pool_size=10`, `_max_overflow=20`, `_timeout=30`, `_recycle=1800` via settings defaults.
5. **Overall:** **PASS**
6. **Product owner feedback:** Login and health stay up on the shared amvara3 stack with no pool timeouts or stuck transactions after a health burst. Keep **production-urgent** so promote to master can follow after closer archives. Production amvara9 was out of scope for this task's local Docker instructions.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health` (GET, repeatedly)
   2. `http://127.0.0.1:14202/api/token` (POST)
8. **Relevant log excerpts:**
   ```
   INFO: ... "POST /token HTTP/1.1" 200 OK
   pos.access ... method=POST path=/token status=200 duration_ms=213
   (no QueuePool|TimeoutError matches in pos-back --since 20m)
   idle_in_tx=0 (pg_stat_activity)
   pytest: 11 passed, 1 warning in 3.76s
   ```
