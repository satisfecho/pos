# Follow-up #625: extract next main.py slice (courier portal)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/626
- **626**

## Problem / goal
Continue ordered `main.py` reduction from `docs/0124-reduce-main-py-size.md` after provider portal slice (#625) shipped. Next slice (plan #4): courier portal `/courier/*` → `back/app/courier_routes.py`.

No URL/auth/behaviour change. Keep app/lifespan/middleware/health and thin `include_router` wiring in `main.py`. Prefer one slice this issue. If only this slice lands, open the next follow-up GitHub issue before close (partial-close gate #623).

Already done: slice 1 promos (#601), slice 2 loyalty (#624), slice 3 provider portal (#625; image upload still in `main.py`).

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0124-reduce-main-py-size.md` (slice 4 row) and mirror the provider portal extraction pattern from #625 / `provider_portal_routes.py`.
- Extract courier portal `/courier/*` into `back/app/courier_routes.py` (courier-scoped auth; smaller than orders).
- Wire with `include_router` in `main.py` with identical paths, tags, and auth dependencies.
- Update inventory in `docs/0124-reduce-main-py-size.md` (mark slice 4 Done; leave later slices listed).
- Run domain pytest covering courier portal (e.g. `tests/test_courier_orders.py`) plus `/health`; spot-check OpenAPI courier paths if useful.
- Prefer one slice this issue. If closing partial, open GitHub follow-up issue(s) for the next plan slice (translations / #5+) before close; do not invent FEAT files for later slices (001 will pick those up).
- Out of scope: big-bang split of orders/reservations; slices 5+ in this same task; optional later move of provider product image upload; inventing FEAT task files.
- After tester PASS and closer CLOSED, promote follows normal cadence (not security-urgent).

## Status
- **Started:** 2026-12-14T19:54:54Z
- Slice 4 (courier portal) extracted and wired.
- Remaining plan slices 5+ intentionally not done in this task (partial delivery).

## What changed
- Added `back/app/courier_routes.py` with `/me`, `/orders`, `/orders/{order_id}`, `/orders/{order_id}/actions` and courier-only helpers.
- Wired `app.include_router(courier_router, prefix="/courier", tags=["Courier"])` in `main.py`.
- Left shared `_order_channel_value` in `main.py` (used by public delivery / order payloads).
- Updated inventory in `docs/0124-reduce-main-py-size.md` (slice 4 Done; next = translations).

**Delivery:** partial

## Testing instructions

1. Backend unit tests (required):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_courier_orders.py -q
   ```
   Expect: all tests pass (11 passed when coded).

2. Health smoke:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -c "from fastapi.testclient import TestClient; from app.main import app; c=TestClient(app); print(c.get('/health').status_code)"
   ```
   Expect: `200`.

3. OpenAPI path spot-check (optional):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -c "from fastapi.testclient import TestClient; from app.main import app; c=TestClient(app); oa=c.get('/openapi.json').json(); print(sorted(p for p in oa['paths'] if p.startswith('/courier')))"
   ```
   Expect: `/courier/me`, `/courier/orders`, `/courier/orders/{order_id}`, `/courier/orders/{order_id}/actions`.

4. Docs gate: `docs/0124-reduce-main-py-size.md` marks slice 4 Done and lists slice 5+ as remaining.

5. Closer (#623): create follow-up GitHub issue for plan slice 5 (translations `/i18n`) before archive; do not invent FEAT files.

**Coder self-check (2026-12-14):** `tests/test_courier_orders.py` 11 passed; OpenAPI courier paths present; `/health` 200 via TestClient.
