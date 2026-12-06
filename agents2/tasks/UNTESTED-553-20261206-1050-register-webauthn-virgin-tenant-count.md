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
