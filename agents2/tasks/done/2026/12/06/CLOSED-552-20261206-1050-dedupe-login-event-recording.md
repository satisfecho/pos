---
## Closing summary (TOP)

- **What happened:** Password and WebAuthn login success recording diverged (scope, summary, method payload), risking audit and last_login_at drift.
- **What was done:** Shared `login_events.record_login_success` now backs password (`/token`, `/token/otp`) and WebAuthn verify; activity summary aligned to `Login OK ({scope})` with optional `method`.
- **What was tested:** `tests/test_login_events.py` plus optional `test_tenant_activity_audit.py` / `test_webauthn_auth.py` (17 passed); health 200; overall PASS.
- **Why closed:** All criteria passed.
- **Closed at (UTC):** 2026-12-06 10:59
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-06T10:58:59Z; end 2026-12-06T10:59:09Z. Log window: ~10:52–10:59 UTC (back reload + pytest).
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development` (synced).
3. **What was tested:** Shared `login_events.record_login_success` for password + WebAuthn; unit/API coverage; doc note; wiring in `main` / `webauthn_routes`.
4. **Results:**
   - `tests/test_login_events.py` (2 tests) **PASS** - included in 17 passed run.
   - Optional regression `test_tenant_activity_audit.py` + `test_webauthn_auth.py` **PASS** - combined command: `17 passed, 2 warnings in 3.87s`.
   - Shared helper present: `back/app/login_events.py` `record_login_success`; password via `main._record_login_event` (`method="password"`); WebAuthn verify calls helper with `method="webauthn"`; no `webauthn_routes._record_login`.
   - Docs: `docs/0115-passkeys-webauthn.md` notes shared helper + `method=webauthn` **PASS**.
   - Health: `GET http://127.0.0.1:14202/api/health` → 200 `{"status":"ok"}` **PASS**.
   - Manual UI login/activity check: skipped (optional; backend unit coverage asserts comparable events and `Login OK (tenant)` with methods).
5. **Overall:** **PASS**
6. **Product owner feedback:** Password and passkey login now share one recorder, so Security activity and `last_login_at` stay aligned. Optional `method` in the activity payload makes audit trails clearer without forking side effects. No UI change required for this fix.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health` (API only; N/A - no browser flow)
8. **Relevant log excerpts:**
   ```
   .................                                                        [100%]
   17 passed, 2 warnings in 3.87s
   curl /api/health → 200 {"status":"ok"}
   pos-back: WatchFiles detected changes in 'app/login_events.py'. Reloading...
   ```
   Note: concurrent `pos-front` TS2339 errors for WaiterFloor `markOrderPickedUp` / `canMarkPickedUp` are unrelated to #552 (backend-only).
