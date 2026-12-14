# Follow-up #624: extract next main.py slice (provider portal)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/625
- **625**

## Status
- **Started:** 2026-12-14T19:36:00Z
- **Implemented:** 2026-12-14T19:40:00Z
- Slice 3 shipped: `/provider/me` + catalog + products CRUD → `provider_portal_routes.py`. Image upload left in `main.py` (shared image helpers).

## Problem / goal
Continue ordered `main.py` reduction from `docs/0124-reduce-main-py-size.md` after loyalty slice (#624) shipped. Next slice (plan #3): provider portal `/provider/me` (and catalog/product provider routes only if clean) → `provider_portal_routes.py`.

No URL/auth/behaviour change. Keep app/lifespan/middleware/health and thin `include_router` wiring in `main.py`. If only this slice lands, open the next follow-up GitHub issue before close (partial-close gate #623).

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0124-reduce-main-py-size.md` (slice 3 row) and mirror the loyalty extraction pattern from #624 / `loyalty_routes.py`.
- Extract provider portal `/provider/me` into `back/app/provider_portal_routes.py`; move related catalog/product provider routes only when the cut is clean (provider-scoped auth already in `security`).
- Wire with `include_router` in `main.py` with identical paths, tags, and auth dependencies.
- Update inventory in `docs/0124-reduce-main-py-size.md` (mark slice 3 Done; leave later slices listed).
- Run domain pytest covering provider portal plus `/health` (and spot-check OpenAPI provider paths if useful).
- Prefer one slice this issue. If closing partial, open GitHub follow-up issue(s) for the next plan slice (courier / #4+) before close; do not invent FEAT files for later slices (001 will pick those up).
- Out of scope: big-bang split of orders/reservations; slices 4+ in this same task; inventing FEAT task files.
- After tester PASS and closer CLOSED, promote follows normal cadence.

## What was done
- Added `back/app/provider_portal_routes.py` with `GET/PUT /provider/me`, `GET /provider/catalog`, `GET/POST /provider/products`, `PUT/DELETE /provider/products/{id}`.
- Wired `app.include_router(provider_portal_router, prefix="/provider", tags=["Provider"])` in `main.py`.
- Left `POST /provider/products/{id}/image` in `main.py` (depends on shared `optimize_image` / raster helpers).
- Updated `docs/0124-reduce-main-py-size.md` (slice 3 Done; inventory refreshed) and `docs/0014-provider-portal.md` (module note).
- Added `back/tests/test_provider_portal_api.py`.

**Delivery:** partial

Remaining ordered work (closer should open GitHub follow-up before archive per #623): plan slice 4 courier portal `/courier/*` → `courier_routes.py`; optional later move of provider product image upload when shared image helpers are extracted.

## Testing instructions

**Delivery:** partial

1. Backend unit tests (must pass):
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back \
     python3 -m pytest tests/test_provider_portal_api.py tests/test_personal_providers_api.py tests/test_provider_images.py -q
   ```
2. Health: `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health` (or local HAProxy port) → `200`.
3. OpenAPI spot-check: paths `/provider/me`, `/provider/catalog`, `/provider/products`, `/provider/products/{product_id}`, `/provider/products/{product_id}/image` still present with the same methods.
4. Docs gates: `docs/0124-reduce-main-py-size.md` marks slice 3 Done and lists courier as next; `docs/0014-provider-portal.md` notes `provider_portal_routes.py`.
5. No URL/auth/behaviour change expected for provider portal UI (`/provider`).

Coder verification (2026-12-14): 15 passed on the pytest set above; `/api/health` 200; OpenAPI provider paths intact.
