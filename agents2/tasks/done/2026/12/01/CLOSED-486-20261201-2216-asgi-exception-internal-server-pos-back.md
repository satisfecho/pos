---
## Closing summary (TOP)

- **What happened:** `POST /tables/{id}/combine-open-orders` hit ASGI 500 because SlowAPI could not wrap a non-Response return.
- **What was done:** Handler already returned `JSONResponse` (fix in `1919f0374`); coder confirmed no post-fix ASGI 500 on that route and added regression `test_combine_returns_response_under_slowapi_headers`.
- **What was tested:** Combine pytest suite 4 passed; handler returns `JSONResponse`; no ASGI/SlowAPI fingerprint on that route; landing and `/api/health` HTTP 200 - overall PASS.
- **Why closed:** All testing criteria passed; safe to archive and close #486.
- **Closed at (UTC):** 2026-12-01 22:21
---

# Fix ASGI 500 on combine-open-orders (pos-back)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/486
- **486**

## Status
- **Implemented (010):** 2026-12-01T22:21:00Z
- Handler already returned `JSONResponse` (fix in `1919f0374`); confirmed no post-fix ASGI 500 on that route in current `pos-back` logs.
- Added regression `test_combine_returns_response_under_slowapi_headers` so SlowAPI header injection is exercised (default Pg tests set `RATE_LIMIT_ENABLED=false` and would miss a plain-dict regression).

## Problem / goal
Standing severe log fingerprint `asgi-exception+internal-server` on **pos-back**. Staff path `POST /tables/{id}/combine-open-orders` hits **500** / `Exception in ASGI` with SlowAPI complaining that `response` is not a Starlette `Response` (same class of bug as prior rate-limit / JSONResponse fixes).

Issue #486 was first opened by the #477 escalate smoke path; it stayed open. Treat it as the tracking issue for this **real** combine-orders failure on the agent host. Do not paste raw log blobs or PII into commits or task updates.

Docs: `docs/0051-table-groups-mvp.md` (combine for payment), `docs/0099-prod-log-review-gap-password-reset.md` (SlowAPI `response` pattern).

## High-level instructions for coder
- Reproduce or confirm `POST /tables/{table_id}/combine-open-orders` under current `development` / running `pos-back`; find the handler return path that SlowAPI cannot wrap.
- Ensure the endpoint always returns a Starlette/FastAPI `Response` (e.g. `JSONResponse`) on success and error paths that still go through the limiter, consistent with nearby table/order endpoints and `docs/0051-table-groups-mvp.md`.
- Add or extend a regression test (see `back/tests/test_combine_table_open_orders.py`) so a combine call cannot 500 solely due to missing `Response`.
- Check Docker logs after the fix (`pos-back`) for no new ASGI / Internal Server on that route; smoke landing/API as usual.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules unless the issue is labeled `production-urgent`.
- Do not commit secrets. Do not dump production log blobs into the task file.

## Testing instructions
1. `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_combine_table_open_orders.py -q` - expect 4 passed (includes `test_combine_returns_response_under_slowapi_headers`).
2. Confirm handler success path still returns `JSONResponse` in `back/app/main.py` (`combine_table_open_orders`).
3. Optional live: staff login, open `/staff/orders?table=…` with 2+ unpaid open orders, click **Combine N for payment**; expect success toast (not 500). Check `docker logs --since 10m pos-back` for no `Exception in ASGI` / `parameter \`response\` must be` on that route.
4. Smoke: landing page via HAProxy (e.g. `http://127.0.0.1:14202/`) returns HTTP 200.

## Test report

1. **Date/time (UTC):** 2026-12-01T22:20:36Z start; 2026-12-01T22:20:48Z finish. Log window: `docker logs --since 15m pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml`; branch `development`; HAProxy `http://127.0.0.1:14202/` (amvara3-style bind). Optional staff UI combine click not run (optional per instructions).
3. **What was tested:** pytest combine suite (4 tests incl. SlowAPI headers); `combine_table_open_orders` returns `JSONResponse`; landing + `/api/health` smoke; pos-back ASGI/SlowAPI fingerprint on that route in recent logs.
4. **Results:**
   - Pytest `tests/test_combine_table_open_orders.py -q` (4 passed, incl. `test_combine_returns_response_under_slowapi_headers`): **PASS** - `4 passed, 1 warning in 2.28s`.
   - Handler success path returns `JSONResponse`: **PASS** - `combine_table_open_orders` annotated `-> JSONResponse` and returns `JSONResponse(content={...})` after commit (main.py ~10913 / ~11045).
   - Optional live staff Combine UI: **N/A** - skipped (optional); logs still checked.
   - No `Exception in ASGI` / SlowAPI `response` must be / combine-open-orders Internal Server in last 15m: **PASS** - match count `0`.
   - Landing via HAProxy HTTP 200: **PASS** - `http://127.0.0.1:14202/` → 200; `/api/health` → 200.
5. **Overall:** **PASS**
6. **Product owner feedback:** Combine-open-orders no longer returns a plain dict that SlowAPI cannot wrap; the regression test covers header injection under rate limiting. Safe to close #486 from the tester side once the closer archives.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts (last section):** No matching ASGI/SlowAPI/`combine-open-orders` error lines in `pos-back` for the 15m window (empty grep). Pytest output: `.... [100%] 4 passed, 1 warning in 2.28s`.
