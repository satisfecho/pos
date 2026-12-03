# SQLAlchemy pool and idle-in-transaction (#490)

## Symptom

`pos-back` exhausts the QueuePool; PostgreSQL shows app connections stuck in **`idle in transaction`**; HAProxy returns **503 NOSRV** for `/api/*` (login/`/api/token` and `/api/health` fail) while the Angular front still returns 200.

## Cause

1. Default engine used `create_engine(..., pool_pre_ping=True)` with no explicit pool size → SQLAlchemy defaults **5 + 10 = 15**.
2. Background workers (newsletter, platform feature digest, owner digest) opened a `Session` and **awaited** idle sleep or SMTP **while the session stayed open**, leaving Postgres in `idle in transaction`.
3. Staff OTP enrollment middleware could `await call_next` **inside** a `with Session(...)` block (same leak pattern for that request).
4. Some background email helpers held a Session across SMTP I/O.

## Fix (code)

- **`back/app/db.py`**: explicit `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle` (env-tunable); `get_session` always rolls back/closes so connections are not returned still in a transaction.
- **Workers / middleware / background email**: never hold a Session across `await` / long I/O; idle waits and SMTP happen with the connection returned to the pool.
- Pool checkout timeouts map to HTTP **503** via a SQLAlchemy `TimeoutError` handler.

## Env knobs (`config.env`)

| Variable | Default | Meaning |
|----------|---------|---------|
| `DB_POOL_SIZE` | `10` | Persistent pool size |
| `DB_MAX_OVERFLOW` | `20` | Extra connections above pool_size |
| `DB_POOL_TIMEOUT` | `30` | Seconds to wait for a checkout |
| `DB_POOL_RECYCLE` | `1800` | Recycle connections after N seconds |

Do **not** "fix" leaks only by raising the pool to a huge number.

## Ops smoke

```bash
# API up
curl -sS -o /dev/null -w "%{http_code}\n" --max-time 15 http://127.0.0.1:4202/api/health

# No multi-minute idle-in-transaction pile-up from the app
docker exec pos-postgres psql -U pos -d pos -c \
  "SELECT state, count(*) FROM pg_stat_activity WHERE datname = current_database() GROUP BY 1;"

docker logs pos-back --since 15m 2>&1 | grep -E "QueuePool|TimeoutError" || true
```

Immediate relief on production if already stuck: restart `pos-back` to drop leaked connections; the code fix is still required.
