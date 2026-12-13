# Auth: rotate refresh tokens and detect reuse

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/597
- **597**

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
