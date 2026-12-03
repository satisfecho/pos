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
- [ ] No multi-minute `idle in transaction` pile-up from the app under concurrent polling + workers
- [ ] Login and `/api/health` work without HAProxy NOSRV from pool starvation
- [ ] No steady-state QueuePool timeout spam in `pos-back` logs
- [ ] Explicit pool config documented; leak fixed at source
- [ ] Smoke / tests cover the regression

## Status
- **ready-for-dev** (created from Maestro ops diagnosis → #490)
