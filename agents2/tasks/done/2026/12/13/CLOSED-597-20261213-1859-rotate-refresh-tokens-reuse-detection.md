---
## Closing summary (TOP)

- **What happened:** Refresh JWTs stayed valid until expiry with no rotation or reuse detection, so a stolen refresh cookie remained usable for the full window (#597).
- **What was done:** Shipped `refresh_token_family` migration, mint on login paths, rotate on `POST /refresh`, revoke family on spent-jti reuse and logout; password change/reset still bump `token_version`; updated `docs/SECURITY-REVIEW.md`.
- **What was tested:** Migration applied; pytest rotation + password suites 18 passed; SECURITY-REVIEW row OK; API smoke login/refresh/reuse returned 200/200/401/401 (PASS).
- **Why closed:** All testing criteria passed; ready for night promote while `security` stays on #597.
- **Closed at (UTC):** 2026-12-13 21:24
---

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

## Test report

1. **Date/time (UTC):** start 2026-12-13T21:23:29Z; end ~2026-12-13T21:24:00Z. Log window: last ~15m on `pos-back` / `pos-front`.
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style; HAProxy `127.0.0.1:14202`). Branch `development` @ `bb19d086a`. `BASE_URL=http://127.0.0.1:14202`.
3. **What was tested:** migration includes `20261213191500_refresh_token_family`; pytest rotation + password suites; SECURITY-REVIEW refresh row; optional login/refresh/reuse API smoke (no tokens recorded).
4. **Results:**
   - Migration / schema includes `20261213191500`: **PASS** - `python -m app.migrate` reports applied; DB version `20261213223000`.
   - `pytest tests/test_refresh_token_rotation.py tests/test_password_reset.py tests/test_user_password_update.py -q`: **PASS** - `18 passed` in ~8s.
   - `docs/SECURITY-REVIEW.md` Refresh token row describes rotation + reuse detection (#597): **PASS** - row states family mint, `current_jti` rotation, spent-jti family revoke, HttpOnly/SameSite/secure.
   - Optional API smoke (login → refresh → reuse old → rotated after reuse): **PASS** - HTTP `200` / `200` / `401` / `401`; refresh cookie present after login; no raw tokens logged.
5. **Overall:** **PASS**
6. **Product owner feedback:** Stolen refresh cookies are now one-shot: reuse kills that device family while other sessions survive. Password change / reset paths still cancel live families via existing tests. Ready for closer and night promote while `security` stays on #597.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/` (200)
   2. `http://127.0.0.1:14202/api/health` (200)
   3. `http://127.0.0.1:14202/api/token` (POST, 200)
   4. `http://127.0.0.1:14202/api/refresh` (POST rotate 200; reuse 401; after-reuse 401)
8. **Relevant log excerpts:**
   ```
   migrate: 20261213191500_refresh_token_family.sql (status: applied)
   pytest: .................. [100%] 18 passed, 2 warnings in 8.04s
   pos.access POST /token status=200
   pos.access POST /refresh status=200
   pos.access POST /refresh status=401
   ```
   Note: unrelated `pos-front` TS2322 OfflineQueueItem / tip_amount errors and older IndentationError noise in back logs are outside this task scope.
