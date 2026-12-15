---
## Closing summary (TOP)

- **What happened:** Plan slice 5 extracted translations / i18n CRUD from `main.py` into `translation_routes.py` with unchanged `/i18n` paths and auth.
- **What was done:** Added `back/app/translation_routes.py`, wired `include_router` in `main.py`, and marked slice 5 Done in `docs/0124-reduce-main-py-size.md` / `docs/0012-translation-implementation.md`.
- **What was tested:** Tester PASS - health 200, OpenAPI get+put on `/i18n/{entity_type}/{entity_id}`, `test_report_export_i18n.py` 3 passed, docs inventory OK.
- **Delivery:** partial
- **Follow-ups:** Created follow-up: #628
- **Why closed:** Slice 5 acceptance passed; remaining plan slices continue via follow-up (#623 partial-close gate).
- **Closed at (UTC):** 2026-12-14 20:17
---

# Follow-up #626: extract next main.py slice (translations / i18n)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/627
- **627**

## Status
- Implementation complete (slice 5 only). Renamed to UNTESTED for tester.
- **Delivery:** partial

## Problem / goal
Continue ordered `main.py` reduction from `docs/0124-reduce-main-py-size.md` after courier portal slice (#626) shipped. Next slice (plan #5): translations / i18n (`/i18n` / translation CRUD) → `back/app/translation_routes.py`.

No URL/auth/behaviour change. Keep app/lifespan/middleware/health and thin `include_router` wiring in `main.py`. Prefer one slice this issue. If only this slice lands, open the next follow-up GitHub issue before close (partial-close gate #623).

Already done: slice 1 promos (#601), slice 2 loyalty (#624), slice 3 provider portal (#625; image upload still in `main.py`), slice 4 courier portal (#626; shared `_order_channel_value` stays in `main.py`).

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0124-reduce-main-py-size.md` (slice 5 row) and mirror the courier / provider portal extraction pattern from recent slices (`courier_routes.py`, `provider_portal_routes.py`).
- Extract translations / i18n (`/i18n` / translation CRUD) into `back/app/translation_routes.py` (small, permission-gated; ~110 lines per plan).
- Wire with `include_router` in `main.py` with identical paths, tags, and auth dependencies.
- Update inventory in `docs/0124-reduce-main-py-size.md` (mark slice 5 Done; leave later slices listed).
- Run domain pytest covering translations / i18n plus `/health`; spot-check OpenAPI `/i18n` paths if useful.
- Prefer one slice this issue. If closing partial, open GitHub follow-up issue(s) for the next plan slice (taxes / #6+) before close; do not invent FEAT files for later slices (001 will pick those up).
- Out of scope: big-bang split of orders/reservations; slices 6+ in this same task; optional later move of provider product image upload; inventing FEAT task files.
- After tester PASS and closer CLOSED, promote follows normal cadence (not security-urgent).

## What was implemented
- New `back/app/translation_routes.py`: `GET/PUT /i18n/{entity_type}/{entity_id}` with same `TRANSLATION_READ` / `TRANSLATION_WRITE` gates and tenant scoping.
- `main.py`: `include_router(translation_router, prefix="/i18n", tags=["Translations"])`; removed inline handlers (~108 lines net).
- Docs: `docs/0124-reduce-main-py-size.md` (slice 5 Done + inventory); `docs/0012-translation-implementation.md` (module path).
- Remaining plan slices (taxes #6+) intentionally not done in this issue - closer must open follow-up GitHub issue before archive (#623).

## Testing instructions

**Delivery:** partial

1. Confirm `back/app/translation_routes.py` exists and `main.py` has `include_router(translation_router, prefix="/i18n", tags=["Translations"])` with no inline `@app.get/put("/i18n/...")`.
2. Health: `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health` (or local HAProxy port) → `200`.
3. OpenAPI: from back container, load `/openapi.json` and confirm path `/i18n/{entity_type}/{entity_id}` exposes `get` and `put`.
4. Pytest: `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_report_export_i18n.py -q` → pass (related i18n helpers; no dedicated translation CRUD test file yet).
5. Docs gate: `docs/0124-reduce-main-py-size.md` marks slice 5 Done; follow-ups point at taxes (#6). `docs/0012-translation-implementation.md` references `translation_routes.py`.
6. Closer (#623): before archive, create GitHub follow-up issue for plan slice 6 (taxes / `tax_routes.py`); do not invent a FEAT file here.

Coder smoke (2026-12-14): health 200; OpenAPI get+put on `/i18n/{entity_type}/{entity_id}`; `test_report_export_i18n.py` 3 passed; `main.py` ~19,736 lines.

## Test report

1. **Date/time (UTC):** 2026-12-14T20:16:25Z start → 2026-12-14T20:16:41Z end. Log window: ~20:13–20:17 UTC.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3-style: HAProxy `127.0.0.1:14202`). Branch: `development`. `BASE_URL` N/A (API-only).
3. **What was tested:** Wiring of `translation_routes.py` + `include_router`; health; OpenAPI `/i18n/{entity_type}/{entity_id}` get+put; pytest `test_report_export_i18n.py`; docs inventory for slice 5 Done and taxes #6 next; closer #623 reminder (no FEAT invented).
4. **Results:**
   - `translation_routes.py` exists (108 lines); `main.py` has `include_router(translation_router, prefix="/i18n", tags=["Translations"])` at L943; no inline `@app.get/put("/i18n/...")` — **PASS**
   - Health `curl http://127.0.0.1:14202/api/health` → `200` — **PASS**
   - OpenAPI path `/i18n/{entity_type}/{entity_id}` exposes `get` + `put`, tags `["Translations"]` — **PASS**
   - `pytest tests/test_report_export_i18n.py -q` → `3 passed in 0.02s` — **PASS**
   - Docs: `docs/0124-reduce-main-py-size.md` slice 5 **Done** → `translation_routes.py`; slice 6 Taxes → `tax_routes.py`. `docs/0012-translation-implementation.md` references `translation_routes.py` — **PASS**
   - Closer gate #623 noted (create follow-up for taxes / slice 6; no FEAT file invented by tester) — **PASS** (handoff)
5. **Overall:** **PASS**
6. **Delivery:** **partial** (slice 5 only; taxes #6+ remaining for closer follow-up issue)
7. **Product owner feedback:** Translations CRUD is cleanly extracted behind the same `/i18n` paths and permission gates with no behaviour change. Health and OpenAPI still advertise get/put under the Translations tag. Remaining main.py reduction should continue with taxes as the next planned slice via a new GitHub issue.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health` (200)
   2. `http://127.0.0.1:8020/openapi.json` (via back container; path `/i18n/{entity_type}/{entity_id}` get+put)
9. **Relevant log excerpts:**
   - HAProxy: `GET /api/health HTTP/1.1` → 200 at 20:16:28 UTC
   - Back: `GET /openapi.json` → 200 (`request_id=40e8fe0a-…` at 20:16:35 UTC)
   - Pytest: `3 passed in 0.02s`
