# Auth: rotate refresh tokens and detect reuse

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/597
- **597**

## Status
Implemented on **development**. Waiting for tester.

## Problem / goal
Refresh JWTs are not rotated: the same cookie stays valid until `REFRESH_TOKEN_EXPIRE_DAYS` (`docs/SECURITY-REVIEW.md`). If a refresh token is stolen, it remains usable for the full window. Access tokens stay short-lived; `User.token_version` already supports global revocation.

Ship rotation on use plus reuse detection (invalidate the refresh family if a rotated/revoked refresh is presented). Keep HttpOnly cookies; leave the PRODUCTION `secure` flag unchanged.

Out of scope: replacing JWT with server sessions unless rotation cannot work without it; public exploit write-ups.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while **`security`** remains on #597.
- On refresh (`back/app/security.py` / token refresh route in `main.py`): issue a new refresh JWT, persist enough state to know the previous one is spent, and set the new HttpOnly cookie.
- If a spent or unknown refresh is presented (reuse), invalidate that token family (or bump `token_version` if that is the existing family kill-switch) so neither thief nor original holder can keep refreshing with the stolen value.
- Do not log raw refresh tokens. Keep cookie flags: `httponly`, `samesite=lax`, `secure` when `PRODUCTION`.
- Add backend tests: happy-path rotation invalidates the old refresh; reuse of the old refresh fails and stops further use of the family. Do not paste stolen-token PoCs into docs.
- Update `docs/SECURITY-REVIEW.md` Refresh token row to describe rotation + reuse detection.

## What shipped
- Table `refresh_token_family` (migration `back/migrations/20261213191500_refresh_token_family.sql`): one family per login; `current_jti` is the only live refresh.
- Login (`POST /token`, `POST /token/otp`, WebAuthn login) mints a family and sets the refresh cookie.
- `POST /refresh` rotates `jti`, sets a new HttpOnly refresh cookie, and on reuse of a spent jti revokes that family (other device families stay valid).
- `POST /logout` revokes the cookie's family. Password change / password reset still bump `token_version` and revoke live families.
- Cookie flags unchanged: `httponly`, `samesite=lax`, `secure` when `PRODUCTION`.
- Docs: `docs/SECURITY-REVIEW.md` Refresh token row.

## Testing instructions
1. Apply migrations if needed: `docker exec pos-back python -m app.migrate` (schema version includes `20261213191500`).
2. Backend tests (must pass):
   ```bash
   docker exec pos-back python3 -m pytest tests/test_refresh_token_rotation.py tests/test_password_reset.py tests/test_user_password_update.py -q
   ```
3. Confirm `docs/SECURITY-REVIEW.md` Refresh token row describes rotation + reuse detection (not "no rotation").
4. Optional smoke: log in via `POST /token`, call `POST /refresh` (new `refresh_token` Set-Cookie), replay the previous refresh cookie (401), then the rotated cookie also 401 after reuse. Do not paste raw tokens into the issue or task.

Coder already ran step 2: `test_refresh_token_rotation.py` 5 passed; password reset / user password update 13 passed after confirm lookup fix.
