---
## Closing summary (TOP)

- **What happened:** Password `/register` and WebAuthn owner signup decided virgin deploy by loading every User and Tenant into memory, which hurt latency and memory on multi-tenant DBs.
- **What was done:** Shared `get_virgin_bootstrap_tenant` now uses `COUNT(*)` plus an optional `limit(1)` tenant fetch; both auth paths call it. Docs and unit tests updated.
- **What was tested:** 16 pytest cases (virgin helper, owner signup verify, WebAuthn) passed; no full-table virgin `.all()` loads remain; `/api/health` returned 200; docs match.
- **Why closed:** All acceptance criteria passed with a clear PASS test report.
- **Closed at (UTC):** 2026-12-06 15:37
---

# Bug: register/WebAuthn virgin-tenant check loads all users and tenants

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/553
- **553**

## Status
Implemented on **development**. Shared `get_virgin_bootstrap_tenant` uses `COUNT(*)` + optional `limit(1)` tenant fetch; wired from password `/register` and WebAuthn `_create_owner_tenant`.

## Problem / goal
Password `/register` and WebAuthn owner signup (`_create_owner_tenant`) both decide "virgin deploy" by loading **every** `User` and `Tenant` row into memory, then checking `len(users)==0` and `len(tenants)==1`. On a multi-tenant production DB this spikes signup latency and can pressure worker memory.

Goal: keep the same virgin-tenant bootstrap behavior with cheap counts (and at most one Tenant fetch), shared by both auth paths.

Related: `docs/0115-passkeys-webauthn.md`, virgin/bootstrap notes in `docs/0001-ci-cd-amvara9.md`.

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- Replace full-table `.all()` virgin checks in `back/app/main.py` (register) and `back/app/webauthn_routes.py` (`_create_owner_tenant`) with `func.count()` (or equivalent scalars).
- When the single-tenant virgin case matches, fetch that tenant with `limit(1)` / get-by-id - do not materialize all tenants.
- Prefer one shared helper used by password register and WebAuthn signup so the checks cannot drift again.
- Preserve existing virgin-deploy semantics (0 users + exactly 1 tenant → assign owner to that tenant).
- Add/adjust backend tests covering the virgin vs multi-tenant paths; avoid loading large fixtures just to assert counts.
- Do not paste untrusted issue payloads or secrets into code/docs.

## What changed
- Added `owner_signup.get_virgin_bootstrap_tenant(session)` - COUNT users, COUNT tenants, then `select(Tenant).limit(1)` only when virgin.
- `back/app/main.py` `/register` and `back/app/webauthn_routes.py` `_create_owner_tenant` both call the helper.
- Docs: `docs/0115-passkeys-webauthn.md`, `docs/0001-ci-cd-amvara9.md`.
- Tests: `back/tests/test_virgin_bootstrap_tenant.py` (4 unit cases; no large fixtures).

## Testing instructions
1. From repo root (stack up):  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_virgin_bootstrap_tenant.py tests/test_owner_signup_verify.py tests/test_webauthn_auth.py -q`  
   Expect all green (virgin helper 4 + existing signup/webauthn).
2. Confirm no full-table virgin loads remain:  
   `rg -n 'select\(models\.(Tenant|User)\)\)\.all\(\)' back/app/main.py back/app/webauthn_routes.py`  
   near register / `_create_owner_tenant` should find nothing (or only unrelated list endpoints).
3. Optional smoke: `GET /api/health` → `{"status":"ok"}` (e.g. `http://127.0.0.1:14202/api/health` on amvara3).
4. Docs skim: virgin note in `docs/0001-ci-cd-amvara9.md` and shared-helper line in `docs/0115-passkeys-webauthn.md`.

## Test report

1. **Date/time (UTC):** start 2026-12-06T15:36:57Z; end 2026-12-06T15:37:08Z. Log window: `pos-back` since start.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL` N/A (API-only); branch `development` (synced via `./scripts/git-sync-development.sh`).
3. **What was tested:** virgin-bootstrap pytest + related signup/WebAuthn tests; source scan for full-table User/Tenant `.all()` virgin loads; health smoke; docs mentioning shared COUNT helper.
4. **Results:**
   - Pytest virgin + owner signup verify + webauthn: **PASS** - `16 passed` in 3.01s (`tests/test_virgin_bootstrap_tenant.py`, `tests/test_owner_signup_verify.py`, `tests/test_webauthn_auth.py`).
   - No full-table virgin loads in `main.py` / `webauthn_routes.py`: **PASS** - `rg` for `select(models.(Tenant|User))).all()` returned no matches; both call sites use `owner_signup_svc.get_virgin_bootstrap_tenant` (`main.py:3246`, `webauthn_routes.py:128`); helper uses `func.count()` + `limit(1)` (`owner_signup.py:34-40`).
   - Health smoke: **PASS** - `GET http://127.0.0.1:14202/api/health` → `{"status":"ok"}` HTTP 200.
   - Docs skim: **PASS** - `docs/0001-ci-cd-amvara9.md` notes COUNT via `get_virgin_bootstrap_tenant` (#553); `docs/0115-passkeys-webauthn.md` notes shared helper / no full-table loads.
5. **Overall:** **PASS**
6. **Product owner feedback:** Signup virgin detection is now cheap and shared, which is what we needed for multi-tenant memory/latency. Behavior preserved under tests; docs match the implementation. Ready for closer archive.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health`
8. **Relevant log excerpts:**
```
INFO:     172.23.0.7:39900 - "GET /health HTTP/1.1" 200 OK
................                                                         [100%]
16 passed, 2 warnings in 3.01s
```
