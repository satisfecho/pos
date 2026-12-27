# Customer portal MFA (TOTP)

Optional authenticator-app MFA for end-user `/customer` accounts ([#583](https://github.com/satisfecho/pos/issues/583)). Staff 2FA on `User` is unchanged.

## Behaviour

- Secrets and `otp_enabled` live on **`Customer`**, not `User`. Recovery codes are hashed in **`customer_otp_recovery_code`** (SHA-256, 8 codes `XXXX-XXXX`), same pattern as staff `#400`.
- Enroll only after **email verification**. Setup stores a pending TOTP secret; **confirm** with a valid 6-digit code enables MFA and returns plaintext recovery codes once.
- When MFA is already on, **`POST /customer/mfa/setup`** returns **400** `customer_mfa_already_enabled` and does not rotate the secret, clear `otp_enabled`, or delete recovery codes (#654). Disable with the account password, then enroll again.
- Login: `POST /customer/token` with MFA on returns **403** `{ require_otp, temp_token }` (JWT type `customer_otp_pending`, 5 minutes). `POST /customer/mfa/verify` accepts TOTP (window 1) or one unused recovery code, then sets `customer_access_token`.
- Disable and regenerate recovery codes require the **account password**.
- Staff `otp_pending` tokens are rejected on customer verify. `/customer/me` never includes `otp_secret`. Staff HTTP auth and the staff WebSocket also reject `otp_pending` until OTP completes (#676).

## API

| Method | Path | Auth |
|--------|------|------|
| GET | `/customer/mfa/status` | customer cookie |
| POST | `/customer/mfa/setup` | customer cookie, verified email; rejected if MFA already on |
| POST | `/customer/mfa/confirm` | customer cookie |
| POST | `/customer/mfa/verify` | pending token (no cookie yet) |
| POST | `/customer/mfa/disable` | customer cookie + password |
| POST | `/customer/mfa/backup-codes` | customer cookie + password |

Default is **optional** MFA (not required for all customers).

## UI

- `/customer/login` second step when MFA is on (reuse staff OTP copy).
- `/customer` security block: enable (secret + QR), save recovery codes, disable / regenerate with password.

## Tests

- Backend: `back/tests/test_customer_mfa.py`
- Smoke: `npm run test:customer-register-login --prefix front` (MFA section visible; enroll after verify is pytest)
