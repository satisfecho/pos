---
## Closing summary (TOP)

- **What happened:** Courier portal routes were extracted from `main.py` as plan slice 4 of the ordered reduction.
- **What was done:** Added `courier_routes.py` with `/courier/me`, `/courier/orders`, detail, and actions; wired via `include_router`; docs inventory marked slice 4 Done.
- **What was tested:** `tests/test_courier_orders.py` 11 passed; `/health` 200; OpenAPI four `/courier/*` paths present; docs gate PASS.
- **Delivery:** partial
- **Follow-ups:** Created follow-up: #627
- **Why closed:** Slice 4 acceptance passed; remaining plan slices 5+ tracked on #627 (translations / i18n).
- **Closed at (UTC):** 2026-12-14 20:00
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-14T19:59:35Z, end 2026-12-14T19:59:58Z. Log window: `pos-back` / `pos-front` since 2026-12-14T19:59:00Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; branch `development` @ `dfa01ddb7`; no browser (`BASE_URL` N/A).
3. **What was tested:** Courier portal pytest; `/health` via TestClient; OpenAPI `/courier/*` path spot-check; docs inventory slice 4 Done / slice 5+ remaining.
4. **Results:**
   - Backend unit tests (`tests/test_courier_orders.py`): **PASS** - `11 passed` in 6.24s.
   - Health smoke (`GET /health` TestClient): **PASS** - status `200`.
   - OpenAPI courier paths: **PASS** - `['/courier/me', '/courier/orders', '/courier/orders/{order_id}', '/courier/orders/{order_id}/actions']`.
   - Docs gate (`docs/0124-reduce-main-py-size.md`): **PASS** - slice 4 Courier portal marked **Done** → `courier_routes.py`; slice 5 Translations `/i18n` still listed as remaining (~110 lines).
   - Closer partial-close reminder (#623): **PASS (noted)** - Delivery partial; closer must open follow-up for slice 5 before archive.
5. **Overall:** **PASS**
6. **Delivery:** **partial** (slice 4 only; plan slices 5+ remain - closer creates follow-up issue for translations `/i18n`).
7. **Product owner feedback:** Courier portal routes are correctly extracted and still behave as before: all 11 domain tests green, health OK, and OpenAPI still exposes the four `/courier` paths. Inventory doc is consistent with a one-slice delivery; the next ordered cut is translations. No behaviour or auth regressions found in this verification.
8. **URLs tested:** N/A - no browser
9. **Relevant log excerpts:**
   - pytest: `11 passed, 2 warnings in 6.24s`
   - TestClient health: `HTTP Request: GET http://testserver/health "HTTP/1.1 200 OK"` → printed `200`
   - TestClient OpenAPI: `path=/openapi.json status=200` then sorted paths list with the four `/courier/*` routes
   - Wiring check: `back/app/courier_routes.py` present; `main.py` has `include_router(courier_router, prefix="/courier", tags=["Courier"])`
