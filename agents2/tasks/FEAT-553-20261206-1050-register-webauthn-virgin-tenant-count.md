# Bug: register/WebAuthn virgin-tenant check loads all users and tenants

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/553
- **553**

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
