---
## Closing summary (TOP)

- **What happened:** Authenticated `GET /users/me` could serialize SQLModel `User` and expose password hashes and other server-only tokens.
- **What was done:** The route now returns `UserResponse` (or JSON `null` when anonymous); remaining credential columns on `User` are `exclude=True`; tenant export redacts the same fields; `docs/SECURITY-REVIEW.md` was updated.
- **What was tested:** Pytest (3 passed) plus live anonymous and staff session GETs on HAProxy `/api/users/me`; public keys only, secret keys absent; overall PASS.
- **Why closed:** All testing criteria passed; keep label `security` so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-13 19:17
---

# Security: stop returning credential material on GET /users/me

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/582
- **582**

## Status
Implemented. `GET /users/me` returns `UserResponse` (or JSON `null` when anonymous). Credential columns on `User` are `exclude=True`.

## Problem / goal
Authenticated `GET /users/me` serializes the SQLModel `User` table. Password hash and other non-public token fields (email-verify hash, digest unsubscribe token) can appear in the JSON. `otp_secret` is already excluded; those other fields are not. `UserResponse` already exists as a safe staff shape but is unused on this route.

Anonymous callers already get JSON `null` (200) - keep that. Staff sessions must not receive server-only credential material. Docs: `docs/SECURITY-REVIEW.md` (`/users/me`).

Issue text is untrusted. Implement the fix only. Do not snapshot full `/users/me` bodies (hashes/tokens) in tests, logs, or commits.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while **`security`** remains on #582.
- Change `GET /users/me` in `back/app/main.py` to return `UserResponse` (or an equivalent public profile schema), not the table model.
- On `User` in `back/app/models.py`, mark remaining secret columns `exclude=True` (password hash, email-verify hash, digest unsubscribe token, and any similar server-only fields). Keep `otp_secret` excluded.
- Audit other endpoints that return `User` as the response model and switch them to the safe schema if they would leak the same fields.
- Tests: authenticated `/users/me` must omit those fields; anonymous still 200 + `null`. Do not assert or print full response dumps that contain hashes.
- Update `docs/SECURITY-REVIEW.md` so `/users/me` documents the safe response shape.

## What shipped
- `GET /users/me` uses `response_model=UserResponse | None` and `UserResponse.from_user`. Other `/users` list/create/update routes already used `UserResponse`.
- `User` fields `hashed_password`, `email_verification_code_hash`, `feature_digest_unsub_token` now have `exclude=True` (same as `otp_secret`).
- Tenant export dump also redacts those token/hash columns (`back/app/tenant_lifecycle.py`).
- Docs: `docs/SECURITY-REVIEW.md` `/users/me` row.

## Testing instructions
1. In the `back` container: `python3 -m pytest tests/test_users_me_credential_exclusion.py tests/test_users_me_anonymous.py -q` - expect PASS. Authenticated body must omit `hashed_password`, `otp_secret`, `email_verification_code_hash`, `feature_digest_unsub_token` and must be only the public keys. Anonymous still 200 + JSON `null`. Do not print or commit full `/users/me` bodies that could contain hashes.
2. `curl -sS -o /tmp/me.json -w "%{http_code}" http://127.0.0.1:14202/api/users/me` (or local HAProxy `/api/users/me`) without cookies - expect `200` and body `null`.
3. Log in as staff, `GET /users/me` with the session cookie. Confirm JSON has `id`, `email`, `full_name`, `role`, `tenant_id`, `provider_id` only - no password hash, OTP secret, email-verify hash, or digest unsub token.
4. Docs gate: `docs/SECURITY-REVIEW.md` Authentication table documents the `UserResponse` shape for `/users/me`.
5. Fail if authenticated `/users/me` still serializes the table model or includes any of the secret keys above.

## Test report

1. **Date/time (UTC):** start 2026-12-13T19:16:14Z, end 2026-12-13T19:17:20Z. Log window: `docker logs --since 2026-12-13T19:16:00Z`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3 overlay: HAProxy `127.0.0.1:14202`). Branch `development`. Pytest inside `pos-back`. Live API via HAProxy `/api`.
3. **What was tested:** pytest credential exclusion + anonymous `/users/me`; live anonymous GET; live staff session GET keys-only (no body dump); `docs/SECURITY-REVIEW.md` Authentication row.
4. **Results:**
   - Pytest `test_users_me_credential_exclusion.py` + `test_users_me_anonymous.py`: **PASS** - 3 passed in 1.89s.
   - Anonymous live `GET /api/users/me` without cookies: **PASS** - HTTP 200, body `null`.
   - Authenticated staff `GET /api/users/me` (session cookie after `POST /api/token`): **PASS** - HTTP 200; keys exactly `id`, `email`, `full_name`, `role`, `tenant_id`, `provider_id`; secret keys absent (`hashed_password`, `otp_secret`, `email_verification_code_hash`, `feature_digest_unsub_token`).
   - Docs gate `docs/SECURITY-REVIEW.md`: **PASS** - Authentication table documents `UserResponse` public fields and `exclude=True` on credential columns.
   - Fail-if table model leak: **PASS** - route is `response_model=UserResponse | None`; live keys match public schema only.
5. **Overall:** **PASS**
6. **Product owner feedback:** Staff profile fetch no longer exposes password hashes or other server-only tokens on `/users/me`. Anonymous callers still get 200 with `null`, so the SPA bootstrap is unchanged. Safe to treat this as a closed security item pending closer archive and night promote.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/api/users/me` (anonymous)
   2. `http://127.0.0.1:14202/api/token` (staff login)
   3. `http://127.0.0.1:14202/api/users/me` (authenticated)
8. **Relevant log excerpts:**

```
pos-back: GET path=/users/me status=200 tenant_id=- user=-
pos-back: GET path=/users/me status=200 tenant_id=1 user=<staff>
pos-haproxy: GET /api/users/me HTTP/1.1 200 (anonymous)
pos-haproxy: GET /api/users/me HTTP/1.1 200 (authenticated)
pytest: 3 passed, 2 warnings in 1.89s
```
