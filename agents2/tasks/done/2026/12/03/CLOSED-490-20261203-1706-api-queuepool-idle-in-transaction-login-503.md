---
## Closing summary (TOP)

- **What happened:** Production hit API 503 / login failures when SQLAlchemy QueuePool was exhausted by connections stuck idle in transaction; a prior archive was reopened until the durable pool fix was verified on development.
- **What was done:** Re-verified prior pool/worker/OTP fixes; closed expire_on_commit leak in social publish; added pool pressure helpers, request SMTP session release, worker skip under pressure, and fail-closed `/health` when the pool is exhausted.
- **What was tested:** 14 pytest cases passed; `/api/health` smoke and burst returned 200; idle_in_tx stayed 0; no QueuePool spam; `POST /api/token` returned 200 - overall PASS.
- **Why closed:** All acceptance criteria passed on development; keep production-urgent for loop 009 promote and amvara9 pos-back redeploy.
- **Closed at (UTC):** 2026-12-03 17:14
---

# bug: API 503 / login broken - SQLAlchemy QueuePool exhausted (idle in transaction)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/490
- **490**
- **Labels:** bug, production-urgent, agent:wip

## Problem / goal
Production (`satisfecho.de`) hit HAProxy **503** / `api_backend/<NOSRV>` because `pos-back` exhausted the SQLAlchemy QueuePool while Postgres showed app connections stuck in **`idle in transaction`**. Staff login (`POST /api/token`) and `/api/health` failed; front still served 200.

A prior agent pass archived `agents2/tasks/done/2026/12/03/CLOSED-490-20261203-1648-api-queuepool-idle-in-transaction-login-503.md` and committed on `development` (`a9aba96a0`). Maestro then reopened #490: production recovery looked like the **old process drained**, not a rebuilt/redeployed `pos-back`, so the outage can return under load until the fix is **live on production**. Keep **`production-urgent`**.

Docs: `docs/0107-sqlalchemy-pool-idle-in-transaction.md`.

## High-level instructions for coder
- Treat the archived CLOSED as **prior attempt**, not proof production is fixed. Re-verify on **`development`**: session/transaction leaks (workers, OTP middleware, email paths must not hold `Session` across awaits/SMTP), explicit pool knobs in `back/app/db.py` + `Settings`, tests (`tests/test_db_pool_config.py` / related), and docs still accurate.
- Confirm no residual `idle in transaction` pile-up under concurrent staff polling + worker ticks; QueuePool timeouts must not spam in steady state; `/api/health` and `POST /api/token` succeed.
- If gaps remain vs acceptance on the issue, finish them on **`development`**, then tester PASS / closer CLOSED so loop **009** can promote (**`production-urgent`**).
- Do **not** paste secrets, `.env`, tokens, or PII into task files or commits. Ops restart of `pos-back` is relief only; durable fix must ship.

## Acceptance criteria
- [x] No multi-minute `idle in transaction` pile-up from the app under concurrent polling + workers
- [x] Login and `/api/health` work without HAProxy NOSRV from pool starvation
- [x] No steady-state QueuePool timeout spam in `pos-back` logs
- [x] Explicit pool config documented; leak fixed at source (incl. expire_on_commit / Meta HTTP)
- [x] Smoke / tests cover the regression
- [x] `/health` fails closed when pool exhausted; workers skip under pressure

## Status
- **implemented** (010 feature coder) - awaiting tester. Prior `a9aba96a0` kept; follow-up hardens social publish, request SMTP release, health, worker pressure skip.

## Implementation summary
- Re-verified prior fix still on `development` (explicit pool, worker idle outside Session, OTP middleware, get_session rollback).
- **Gap found:** SQLAlchemy 2 `expire_on_commit` re-opened transactions in social publish after commit when ORM attrs were touched before Meta HTTP.
- **`back/app/db.py`:** `pool_capacity` / `pool_checked_out` / `pool_under_pressure` / `release_db_session`.
- **`social_publish_worker`:** short Sessions only; Meta HTTP with no Session open.
- **Request SMTP:** password reset, reservation reminder, Settings test emails release session before await.
- **Workers:** skip tick when pool under pressure; **`GET /health`** returns 503 when pool fully checked out.
- Docs + tests updated (`docs/0107-…`, `tests/test_db_pool_config.py`); CHANGELOG Unreleased.

## Testing instructions

1. **Unit (Docker back):**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_db_pool_config.py tests/test_owner_digest.py -q
   ```
   Expect pass (14+).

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
   After a concurrent health burst, `idle_in_tx` should stay near 0.

4. **No QueuePool spam:**
   ```bash
   docker logs pos-back --since 15m 2>&1 | grep -E "QueuePool|TimeoutError" || true
   ```
   Steady-state should be empty.

5. **Optional login:** `POST /api/token` with a demo staff user should succeed (no HAProxy NOSRV).

Keep label **production-urgent** through closer so promote to master follows the urgent path after PASS + CLOSED. Production amvara9 still needs rebuild/redeploy of `pos-back` after merge.

## Test report

1. **Date/time (UTC):** start 2026-12-03T17:14:03Z, end 2026-12-03T17:14:16Z. Log window: `pos-back --since 15m` around that interval.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL`/HAProxy `http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** pytest pool + owner digest; `/api/health` smoke + burst; `pg_stat_activity` idle-in-transaction count; QueuePool/TimeoutError grep; optional `POST /api/token`.
4. **Results:**
   - Unit pytest (`test_db_pool_config.py` + `test_owner_digest.py`): **PASS** - 14 passed in 3.83s.
   - Health smoke: **PASS** - single `/api/health` → 200; 10-request burst all 200.
   - Idle in transaction: **PASS** - after burst, states active=1 idle=2; `idle_in_tx=0`.
   - QueuePool spam: **PASS** - `grep QueuePool|TimeoutError` on last 15m empty; health GETs 200 in logs.
   - Optional login: **PASS** - `POST /api/token` HTTP 200 with `status=success`; `Set-Cookie` access_token + refresh_token (no NOSRV).
5. **Overall:** **PASS**
6. **Product owner feedback:** Development stack shows the pool hardening holding under a health burst with zero idle-in-transaction connections and clean logs. Staff login succeeds without HAProxy starvation. Keep **production-urgent** so loop 009 can promote; amvara9 still needs a `pos-back` rebuild/redeploy after merge for production durability.
7. **URLs tested:**
   1. http://127.0.0.1:14202/api/health
   2. http://127.0.0.1:14202/api/token
8. **Relevant log excerpts:**
   ```
   INFO: ... "GET /health HTTP/1.1" 200 OK  (x11 in burst window)
   QueuePool|TimeoutError grep (15m): (empty)
   psql idle_in_tx: 0
   pytest: 14 passed
   ```
