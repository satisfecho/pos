---
## Closing summary (TOP)

- **What happened:** Demo tenant 1 was missing seed product Coca Cola Zero (`check_demo_products` fail from 008).
- **What was done:** Ran / verified `seed_demo_products` for tenant 1; wired `reset_demo_data` to call `seed_demo_products` before order re-seed; docs/changelog updated.
- **What was tested:** Seed + check exit 0 (12 demo products incl. Coca Cola Zero); second seed no-op; tenant-scope pytest 5 passed; `reset_demo_data.run` contains `run_products` - overall PASS.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All pass criteria met; tester Delivery complete.
- **Closed at (UTC):** 2026-12-15 10:06
---

# Repair demo products: tenant 1 missing Coca Cola Zero

## GitHub Issues
- **Issue:** (none - enhancement reviewer)
- **0**

## Status
- **WIP started:** 2026-12-15T10:03Z (coder 002)
- **Implemented:** 2026-12-15T10:05Z
- **Delivery:** complete

## Problem / goal

Demo restaurant (tenant **1**) failed `check_demo_products`: the required seed name **Coca Cola Zero** was missing. Take Away / public menu / `test-demo-data.mjs` assume the full `DEMO_PRODUCTS` set. Idempotent repair already exists via `seed_demo_products` (tenant 1 only); it needs to be run (and left green) so preflight stops signaling.

## Evidence (008 preflight / review)

- Digest `/tmp/pos-agent-loop/008-latest-context.txt` (2026-12-15T10:01:51Z): `SIGNAL demo_products_check=fail (run seed_demo_products)`; `G008_NEW_BACKLOG_PAUSE=0`; other demo checks OK (tables, waiting list, delivery orders/settings)
- Local reproduce: `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.check_demo_products` → `Missing demo products for tenant 1: ['Coca Cola Zero']` (exit 1)
- Seed module: `back/app/seeds/seed_demo_products.py` (`DEMO_PRODUCTS` includes Coca Cola Zero; scoped to tenant 1 after #621)
- Checker: `back/app/seeds/check_demo_products.py`
- Deploy already runs seed (`scripts/deploy-amvara9.sh`); daily `reset_demo_data` does **not** call `seed_demo_products` - products can drift until seed is run again
- No open root task owns this theme (only archived repairs, e.g. CLOSED-0-20260722-1320, CLOSED-621)

## High-level instructions for coder

- Work on **`development`**. Sync first: `./scripts/git-sync-development.sh`
- On the failing environment, run:
  `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.seed_demo_products`
  then re-run `python -m app.seeds.check_demo_products` (expect exit **0**, all demo names present)
- Keep seed **tenant 1 only**; do not reintroduce multi-tenant DEMO pollution (#621)
- Do **not** delete existing non-demo / catalog products on tenant 1
- Optional hardening (only if cheap): ensure `reset_demo_data` or documented daily demo reset also runs `seed_demo_products` so Coca Cola Zero cannot stay missing after product deletes - prefer a one-line call or doc note over a large redesign
- Pass criteria: `check_demo_products` exit **0**; second `seed_demo_products` is a no-op for complete tenant 1; non-demo tenants unchanged
- Append **Testing instructions** when implementation is complete

## Implementation notes

- At coding time, tenant 1 already had the full demo set (`check_demo_products` exit 0; double `seed_demo_products` reported already complete / cleanup no-op). Prior 008 signal may have been healed by a concurrent seed.
- Hardening: `back/app/seeds/reset_demo_data.py` now calls `seed_demo_products` before order/reservation re-seed so daily demo reset fills any missing DEMO_PRODUCTS names (tenant 1 only; does not delete existing products).
- Docs: `AGENTS.md`, `docs/0001-ci-cd-amvara9.md`, `docs/testing.md`, `CHANGELOG.md` `[Unreleased]`.
- Pytest: `tests/test_seed_demo_products_tenant_scope.py` - 5 passed.

## Testing instructions

### What to verify

1. Tenant 1 has every `DEMO_PRODUCTS` name (including **Coca Cola Zero**).
2. Second `seed_demo_products` is a no-op when the set is complete.
3. Non-demo tenants are not polluted (tenant-scope regression).
4. `reset_demo_data` source/import includes `run_products` / `seed_demo_products` before order seed.

### How to test

Compose files: `docker-compose.yml` + `docker-compose.dev.yml` (or the overlay in use on the host).

```bash
# 1) Seed + check
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.seed_demo_products
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.seed_demo_products
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.check_demo_products

# 2) Tenant-scope regression
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_seed_demo_products_tenant_scope.py -q

# 3) Confirm reset wires products (no need to wipe demo orders unless you want a full reset)
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -c "from app.seeds import reset_demo_data; import inspect; assert 'run_products' in inspect.getsource(reset_demo_data.run)"
```

Optional full reset (destructive to tenant 1 orders/reservations/waitlist only):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.reset_demo_data
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.seeds.check_demo_products
```

### Pass/fail criteria

- **Pass:** `check_demo_products` exit **0**; second seed says tenant 1 already has the full set; pytest **5 passed**; `reset_demo_data.run` source contains `run_products`.
- **Fail:** missing Coca Cola Zero (or any DEMO name); pytest fails; reset no longer calls `seed_demo_products`.

## Test report

1. **Date/time (UTC):** 2026-12-15T10:05:31Z start; 2026-12-15T10:05:44Z end. Log window: last ~15m on `pos-back` / `pos-front`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; containers `pos-back` (Up), `pos-postgres` healthy; branch `development`; no browser (`BASE_URL` N/A).
3. **What was tested:** Demo product set on tenant 1 (incl. Coca Cola Zero); second `seed_demo_products` no-op; tenant-scope pytest; `reset_demo_data.run` wires `run_products`.
4. **Results:**
   - Tenant 1 has every `DEMO_PRODUCTS` name incl. **Coca Cola Zero**: **PASS** - first seed created 1 missing product; `check_demo_products` → `OK: tenant 1 has all 12 demo products` (exit 0); DB has `Coca Cola Zero`.
   - Second `seed_demo_products` is a no-op when complete: **PASS** - `Tenant 1: already has the full demo product set.`
   - Non-demo tenants not polluted: **PASS** - both seeds reported `Cleanup: no seed-like demo products on non-demo tenants.`; `tests/test_seed_demo_products_tenant_scope.py` → **5 passed**.
   - `reset_demo_data` includes `run_products` / `seed_demo_products` before order seed: **PASS** - `inspect.getsource(reset_demo_data.run)` contains `run_products()` and import from `seed_demo_products`.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Demo menu for tenant 1 is complete again, including Coca Cola Zero, and daily reset now re-fills missing seed names so this gap should not linger. Tenant scoping from #621 still holds under pytest. No UI or production deploy verification was required for this repair.
8. **URLs tested:** N/A - no browser
9. **Relevant log excerpts:**
   - seed1: `Tenant 1: created 1 demo products.` / `Cleanup: no seed-like demo products on non-demo tenants.`
   - seed2: `Tenant 1: already has the full demo product set.`
   - check: `OK: tenant 1 has all 12 demo products (12 total products).`
   - pytest: `5 passed, 2 warnings in 1.51s`
   - pos-back (15m): WatchFiles reloads on seed modules only; no traceback/500 tied to this check.
   - pos-front (15m): no build/error lines in window.
