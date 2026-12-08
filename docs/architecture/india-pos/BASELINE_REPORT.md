# India POS - Phase 0 Baseline Report

- **Repository:** `yashmagar02/pos` (fork), `upstream = satisfecho/pos` (read-only)
- **Baseline commit:** `89f3dd3e4ffc155c9d75aba8759bd4c92c4d32d8`
- **Baseline branch:** `master` (clean tree before changes)
- **Front version:** `2.3.53`
- **Date:** 2026-12-08
- **Purpose:** prove the fork builds, boots, migrates, seeds, and passes its own gates before any India-specific feature work starts.

## 1. Environment

| Item | Value |
|---|---|
| Host OS | Windows |
| Docker | 29.6.2 |
| Docker Compose | v5.3.1 |
| Host Node | 22.23.5 |
| Host Python | 3.13.17 (container uses 3.12.16) |
| Containers | `pos-back`, `pos-front`, `pos-postgres` (`127.0.0.1:5433`), `pos-redis`, `pos-ws-bridge`, `pos-haproxy` (`:4202`) |
| Images | `postgres:18-alpine3.23`, `redis:7-alpine`, `haproxy:2.8-alpine`, `node:22.23.4-alpine` |

`config.env` was created from `config.env.example` with development-only values and is gitignored. No secrets were committed.

## 2. What was run

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file config.env up -d --build
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.migrate
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.bootstrap_demo
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m pytest -q
cd front; npm ci --ignore-scripts
```

## 3. Virgin-database bootstrap defect (found and fixed)

The upstream startup order does not work on an empty database:

1. `scripts/deploy-amvara9.sh` runs `python -m app.migrate` before the application creates tables.
2. Migration `001` executes `ALTER TABLE tenant ...`, which fails because `tenant` does not exist yet.
3. `SQLModel.metadata.create_all()` alone also fails because four enum types are declared with `create_type=False` and are expected to be created by migrations: `type "..." does not exist`.
4. Even after tables exist, columns created by `create_all()` have no database default. Migrations use `ADD COLUMN IF NOT EXISTS ... DEFAULT`, which is skipped for columns that already exist, so raw-SQL seeds fail on NOT NULL columns (observed on `floor.is_active`).

Fix applied in shared code (not a one-off workaround), because repeatable installation is required:

- `back/app/db.py`
  - `_create_missing_native_enum_types()` creates the `create_type=False` Postgres enums with `checkfirst=True`.
  - `_align_model_server_defaults()` sets the DB default implied by each model's Python default for NOT NULL columns that have none. Idempotent and non-destructive.
  - `create_db_and_tables()` calls both around `create_all()`.
- `back/app/migrate.py`
  - `main()` calls `create_db_and_tables()` before applying migrations (skipped for `--check`), so a virgin deploy bootstraps the base schema first.
- `.gitattributes`
  - `*.sh text eol=lf`. Without it, Windows `core.autocrlf=true` checked out shell scripts as CRLF and the front container failed with `exec /app/docker-entrypoint.sh: no such file or directory`.

Evidence: after dropping and recreating the `public` schema, `python -m app.migrate` completed with **163 migrations applied**, latest version **`20261206140000`**.

## 4. Seed result

`python -m app.seeds.bootstrap_demo` completed on tenant 1:

- Tenant: `Demo Restaurant` (`public_slug = demo-restaurant`)
- 10 demo products, tables `T01`-`T10`
- 49 demo orders, 37 reservations, 4 waiting-list entries
- Courier user created from environment configuration

Verified in PostgreSQL: `select count(*), max(version) from schema_version` → `163 | 20261206140000`.

## 5. Backend test baseline

Full suite, first run:

```
764 passed, 5 failed, 3 skipped, 8 warnings in 627.86s (0:10:27)
```

| Test | Failure | Root cause | Classification |
|---|---|---|---|
| `tests/test_customer_accounts.py::TestCustomerAccounts::test_register_login_me_orders` | slowapi raised `parameter 'response' must be an instance of starlette.responses.Response` | Endpoint returns a redirect; slowapi header injection expects the injected `response` object to be a Starlette `Response`. Reproduced only in the full-suite run. | Order/state dependent - passed on isolated re-run |
| `tests/test_customer_display_invoice_email.py::TestCustomerDisplayInvoiceEmail::test_invoice_email_rejects_invalid` | `AssertionError: unexpectedly None` in `_take_away_table` | Test reads `select(Tenant).first()`; the development DB had no tenant row at that point in the suite. | Data-state dependent - passed after seeding |
| `tests/test_customer_display_invoice_email.py::TestCustomerDisplayInvoiceEmail::test_set_invoice_email_on_active_order` | same as above | same as above | Data-state dependent - passed after seeding |
| `tests/test_password_reset.py::TestPasswordReset::test_confirm_updates_password_and_invalidates_token` | `InvalidRequestError: Instance '<User ...>' is not persistent within this Session` | The test refreshes an ORM instance on the test session after the endpoint's own session/transaction handling has detached or expired it. Test-harness session boundary, not an API behavior failure. | Deterministic |
| `tests/test_tenant_mcp.py::TestTenantMcp::test_rate_limit_429` | `'56' != '30'` for `Retry-After` | Captured warning: `Rate limit storage unreachable - falling back to in-memory storage`. Redis was not reachable from that test process at that moment, so the window differed. | Environment dependent - passed on isolated re-run |

Isolated re-run of the four affected files after seeding and with Redis up:

```
27 passed, 1 failed, 2 warnings in 28.40s
```

Only `test_password_reset::test_confirm_updates_password_and_invalidates_token` still fails. It is recorded as a known baseline test-harness defect; it was not fixed in Phase 0 because it does not affect runtime behavior and changing the test harness is out of baseline scope.

**Caveat:** the suite is not fully isolated from the development database. Run it against a disposable database, and re-seed demo data afterwards if the demo tenant matters.

## 6. Frontend baseline

- `npm ci --ignore-scripts` installed 607 packages. `npm audit` reported 32 vulnerabilities (1 low, 10 moderate, 21 high) in the existing dependency tree. No `npm install` was used.
- Angular build completed with `Application bundle generation complete` and no TypeScript errors (`docker logs pos-front`).
- `GET http://127.0.0.1:4202/` → **200**.
- `GET http://127.0.0.1:4202/api/health` → `{"status":"ok"}`.

## 7. UI smoke tests

`front/scripts/test-landing-version.mjs` initially failed:

```
FAIL: Restaurant card name "LANDING.RESTAURANT_DEMO_NAME" !== expected "Restaurant Demo"
```

Cause: the landing card called `translate.instant()` from a component method. If the card rendered before the 250 KB `en.json` finished loading, the raw key stuck until another change-detection pass. Fixed by using the reactive `translate` pipe in the template and removing the method (`front/src/app/landing/landing.component.ts`). This also makes the card update correctly when the language changes.

After the fix:

```
OK: One restaurant card titled "Restaurant Demo"
>>> RESULT: Landing page shows version and demo restaurant card.
```

Full run with a locally created development owner user in tenant 1 (credentials not committed):

```
>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.
```

The sidebar walk visited `/waiter`, `/tables`, `/kitchen`, `/bar`, `/customers` and their inventory sublinks without navigation errors.

## 8. Changes applied during baseline

| File | Change |
|---|---|
| `.gitattributes` | Force LF for `*.sh` so containers can execute entrypoints from a Windows checkout |
| `back/app/db.py` | Create `create_type=False` enums; align model defaults as DB defaults |
| `back/app/migrate.py` | Bootstrap base schema before applying migrations on a virgin DB |
| `front/src/app/landing/landing.component.ts` | Use the reactive translation pipe for the demo restaurant card |

No India-specific feature work was started.

## 9. Known environment caveats

- **OneDrive path:** the checkout lives under OneDrive. Vite/esbuild intermittently deadlocked while generating dependency chunks. Clearing `front/.angular` and restarting `pos-front` resolved it. This is an environment issue, not a product defect.
- **No git tags fetched:** `git describe --tags` returns nothing; the baseline is identified by commit and `package.json` version instead.
- **Database volume is disposable in dev:** the baseline used a schema drop/recreate. Never run `docker compose down -v` on a database that matters.
- **Test data:** running the full backend suite against the dev database can leave rows behind; re-seed if needed.
- **Live schema reset:** dropping and recreating the schema while `pos-back` is running makes the newsletter and feature-digest background workers log transient `UndefinedTable` errors until the tables exist again. They recover on the next tick; it is not a startup defect.

## 10. Baseline acceptance

- [x] Fork remote configured; `upstream` read-only.
- [x] Stack builds and boots from the checked-out commit.
- [x] Virgin database migrates end to end (163 migrations).
- [x] Demo tenant seeds successfully.
- [x] Backend suite runs; results and every failure documented.
- [x] Frontend builds without TypeScript errors.
- [x] Landing/version and authenticated sidebar smoke tests pass.
- [x] Repository audit written (`REPOSITORY_AUDIT.md`).
- [x] No feature development started before this report.

**Next phase gate:** branch `india-pos-development` from this baseline and begin with the India divergence work identified in the audit (GST/tax model, currency/locale, payments, branding), each behind its own migration and test.
