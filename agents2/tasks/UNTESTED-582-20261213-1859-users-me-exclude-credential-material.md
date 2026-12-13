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
