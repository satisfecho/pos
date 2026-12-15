---
## Closing summary (TOP)

- **What happened:** Provider portal routes were extracted from `main.py` as plan slice 3 of the main.py reduction work.
- **What was done:** Shipped `/provider/me`, catalog, and products CRUD into `provider_portal_routes.py` with include_router wiring; left product image upload in `main.py`; updated plan/provider docs and added provider portal API tests.
- **What was tested:** Tester PASS - 15 provider pytest cases, `/api/health` 200, OpenAPI provider paths intact, docs gates for slice 3 Done.
- **Delivery:** partial
- **Follow-ups:** Created follow-up: #626
- **Why closed:** Slice 3 criteria passed; remaining ordered work (courier slice 4+) tracked in #626 per partial-close gate #623.
- **Closed at (UTC):** 2026-12-14 19:43
---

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

## Test report

1. **Date/time (UTC):** started 2026-12-14T19:42:24Z; finished 2026-12-14T19:42:40Z. Log window: `pos-back` since 2026-12-14T19:42:00Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; HAProxy `http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** provider portal pytest set; `/api/health`; OpenAPI provider paths; docs gates for slice 3 Done + `provider_portal_routes.py` note; no behaviour change expected for `/provider` UI.
4. **Results:**
   - Provider pytest (`test_provider_portal_api.py`, `test_personal_providers_api.py`, `test_provider_images.py`): **PASS** - 15 passed in 5.32s.
   - Health `GET /api/health` via HAProxy: **PASS** - HTTP 200.
   - OpenAPI provider paths/methods: **PASS** - `/provider/me` get+put; `/provider/catalog` get; `/provider/products` get+post; `/provider/products/{product_id}` put+delete; `/provider/products/{product_id}/image` post.
   - Docs `docs/0124-reduce-main-py-size.md`: **PASS** - slice 3 marked **Done**; courier listed as next (slice 4).
   - Docs `docs/0014-provider-portal.md`: **PASS** - notes handlers in `provider_portal_routes.py`; image upload remains in `main.py`.
   - Router wiring: **PASS** - `main.py` imports and `include_router(..., prefix="/provider", tags=["Provider"])`; module file present.
5. **Overall:** **PASS**
6. **Delivery:** **partial** (courier slice 4 + optional image-upload extract remain; closer must open follow-up per #623).
7. **Product owner feedback:** Provider portal HTTP surface still matches OpenAPI and tests after the extraction; no regressions in auth/CRUD/image coverage. Safe first slice for main.py reduction; next ordered work is courier portal.
8. **URLs tested:**
   1. http://127.0.0.1:14202/api/health
   2. http://127.0.0.1:14202/api/openapi.json
9. **Relevant log excerpts:**
   ```
   INFO:     172.23.0.7:48354 - "GET /health HTTP/1.1" 200 OK
   INFO:     172.23.0.7:48366 - "GET /openapi.json HTTP/1.1" 200 OK
   ...............  [100%]  15 passed, 2 warnings in 5.32s
   ```
