---
## Closing summary (TOP)

- **What happened:** Issue #624 recovered the next `main.py` reduction slice after #601 by extracting staff and public loyalty/passkit HTTP into `loyalty_routes.py`.
- **What was done:** Shipped slice 2 (`loyalty_routes.py` wired from `main.py`); left order-linked loyalty handlers in `main`; updated `docs/0124-reduce-main-py-size.md`; opened follow-up #625 for provider portal (slice 3).
- **What was tested:** Tester PASS - 16 loyalty pytest passed, `/api/health` 200, OpenAPI loyalty paths present, docs slice 2 Done.
- **Delivery:** partial
- **Follow-ups:** Created follow-up: #625
- **Why closed:** Loyalty slice criteria passed; remaining plan slices tracked via #625 (partial-close gate per #623).
- **Closed at (UTC):** 2026-12-14 19:23
---

# Follow-up #601: extract next main.py slices (loyalty first)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/624
- **624**

## Problem / goal
Recover remaining ordered extractions from `docs/0124-reduce-main-py-size.md` after #601 closed with plan + first slice only (`/promos` → `promo_routes.py`). Next preferred slice: staff `/loyalty/*` (+ public loyalty/passkit HTTP if clean) → `loyalty_routes.py`.

No URL/auth/behaviour change. Keep app/lifespan/middleware/health and thin `include_router` wiring in `main.py`. If only slice 2 lands here, create the next follow-up GitHub issue before closing (do not repeat the #601 forget pattern; see #623).

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Read `docs/0124-reduce-main-py-size.md` and follow plan order (loyalty first unless a later slice is clearly safer).
- Extract staff `/loyalty/*` (and public loyalty/passkit HTTP only if clean) into `loyalty_routes.py`; wire with `include_router` in `main.py` with identical paths and auth.
- Run domain pytest for loyalty plus `/health` after the slice.
- Update the inventory section in `docs/0124-reduce-main-py-size.md` after the extraction.
- Prefer one slice this issue. If closing partial, open GitHub follow-up issue(s) for remaining planned slices before close (link parent #624 / #601).
- Out of scope: big-bang split of orders/reservations; changing promote/009; inventing FEAT files for later slices (001 will pick those up).
- After tester PASS and closer CLOSED, promote follows normal cadence.

## Status
- **WIP started:** 2026-12-14T19:02:00Z
- **Slice shipped:** staff `/loyalty/*` + public loyalty/passkit → `back/app/loyalty_routes.py`
- **Left in `main.py`:** `/orders/{order_id}/loyalty-membership`, `/orders/{order_id}/loyalty/redeem`, earn-on-paid calls
- **Remaining plan slices:** provider portal (#3), courier, translations, taxes, … (see `docs/0124-reduce-main-py-size.md`)

## Implementation notes
- New module: `back/app/loyalty_routes.py` with `router` (prefix `/loyalty`) and `public_router` (full public paths).
- Wired in `main.py`: `include_router(loyalty_router, prefix="/loyalty", tags=["Loyalty"])` and `include_router(loyalty_public_router, tags=["Loyalty"])`.
- Inventory/docs updated in `docs/0124-reduce-main-py-size.md` (slice 2 marked Done).
- `main.py` ~21,035 → ~20,459 lines; ~18 handlers moved.

## Testing instructions

**Delivery:** partial

1. Confirm `back/app/loyalty_routes.py` exists and is imported/wired from `main.py` (no duplicate `@app` loyalty/passkit handlers except the two order-linked ones).
2. From repo root with stack up:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_club_loyalty.py tests/test_loyalty_wallet.py -q
   ```
   Expect all passed (coder saw 16 passed).
3. Health: `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health` (or local HAProxy port) → `200`.
4. Spot-check OpenAPI/docs still lists `/loyalty/program` and `/public/tenants/{tenant_id}/loyalty`.
5. Docs gate: `docs/0124-reduce-main-py-size.md` shows slice 2 **Done** and remaining ordered slices still listed.
6. On PASS + close: closer must open follow-up GitHub issue(s) for next plan slice (provider portal / #3) and record `Created follow-up: #NN` (see #623). Do not invent FEAT files for later slices.

## Test report

1. **Date/time (UTC):** 2026-12-14T19:21:47Z start; 2026-12-14T19:22:06Z end. Log window: ~19:20-19:22Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; `BASE_URL`/HAProxy `http://127.0.0.1:14202`; branch `development` @ `1cdccc073`.
3. **What was tested:** Loyalty slice extraction wiring (`loyalty_routes.py`), domain pytest, `/api/health`, OpenAPI loyalty paths, docs inventory for slice 2 Done + remaining slices.
4. **Results:**
   - Wiring / no duplicate staff+public handlers: **PASS** - `back/app/loyalty_routes.py` exists; `main.py` imports and `include_router` at L918-919; only remaining `@app` loyalty handlers are `PUT /orders/{order_id}/loyalty-membership` and `POST /orders/{order_id}/loyalty/redeem`.
   - Pytest `test_club_loyalty` + `test_loyalty_wallet`: **PASS** - `16 passed, 2 warnings in 6.89s`.
   - Health: **PASS** - `curl http://127.0.0.1:14202/api/health` → `200`; back log `GET /health HTTP/1.1" 200 OK`.
   - OpenAPI spot-check: **PASS** - `/loyalty/program` and `/public/tenants/{tenant_id}/loyalty` present (17 loyalty/passkit paths total).
   - Docs gate: **PASS** - `docs/0124-reduce-main-py-size.md` marks slice 2 **Done**; slices 3-16 still listed; follow-up notes provider portal (#3).
5. **Overall:** **PASS**
6. **Delivery:** **partial** (order-linked loyalty still in `main.py`; remaining plan slices 3+; closer must open follow-up for provider portal / #3 per #623).
7. **Product owner feedback:** Loyalty HTTP extraction looks clean: staff and public/passkit routes live in one module with unchanged paths, and the order-linked redeem/membership endpoints correctly stayed in `main`. Domain tests and OpenAPI still expose the expected surfaces. Closer should open the next GitHub follow-up for provider portal before archive.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health`
   2. `http://127.0.0.1:14202/api/openapi.json` (path inventory only)
9. **Relevant log excerpts:**
   ```
   INFO:     172.23.0.7:48950 - "GET /health HTTP/1.1" 200 OK
   ................  [100%]  16 passed, 2 warnings in 6.89s
   ```
