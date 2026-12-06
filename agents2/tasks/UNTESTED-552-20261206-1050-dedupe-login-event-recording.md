# Dedupe: share login-event recording between password and WebAuthn

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/552
- **552**

## Status
- **Implemented:** 2026-12-06T10:52:18Z
- Shared helper `login_events.record_login_success` used by password (`/token`, `/token/otp`) and WebAuthn `login/verify`.
- Activity summary aligned to `Login OK ({scope})`; optional `method` in payload (`password` / `webauthn`).
- WebAuthn no longer hardcodes `login_scope="tenant"`; uses the same scope resolution as password login.

## Problem / goal
Password login records success via `main._record_login_event`, while WebAuthn uses a forked `_record_login` in `webauthn_routes.py`. The copies already diverge (hardcoded `login_scope="tenant"`, different activity summary, extra `method` payload). New audit fields or inactivity hooks on one path will miss the other, so Security & activity / `last_login_at` drift between auth methods.

Goal: one shared helper for successful login recording used by both password and WebAuthn verify paths.

Related: `docs/0115-passkeys-webauthn.md`; Security activity UI (issue #543 / Settings).

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- Extract a shared `record_login_success(session, user, *, scope, method=None)` (or equivalent) into a neutral module (e.g. `tenant_activity` or small `login_events`) to avoid circular imports between `main` and `webauthn_routes`.
- Call it from password login and WebAuthn `login/verify`; delete or thin the duplicate WebAuthn helper.
- Align behavior: same activity summary shape, consistent `login_scope`, optional `method` for passkey vs password without forking side effects.
- Cover with unit/API tests that both paths write comparable login events / update `last_login_at`.
- Do not paste untrusted issue payloads or secrets into code/docs.

## Implementation notes
- New module: `back/app/login_events.py` (`login_scope_label`, `record_login_success`).
- `main._record_login_event` thinned to call the helper with `method="password"`.
- Removed `webauthn_routes._record_login`; verify path calls helper with `method="webauthn"`.
- Doc note in `docs/0115-passkeys-webauthn.md`.
- Tests: `back/tests/test_login_events.py` (2 passed in Docker).

## Testing instructions
1. From repo root with stack up:  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_login_events.py -q --tb=short`  
   Expect 2 passed.
2. Optional regression: `tests/test_tenant_activity_audit.py` and `tests/test_webauthn_auth.py` still pass.
3. Manual (optional): password login as a tenant owner; confirm Settings → Security / activity shows `Login OK (tenant)` and `last_login_at` updates. Passkey login (if available) should show the same summary shape with `method=webauthn` in activity payload.
4. Docs touched: `docs/0115-passkeys-webauthn.md` (shared helper note). No handbook screenshots (backend-only).
