# Enforce staff 2FA (#481)

Tenant owners and admins can require every staff account to use TOTP (authenticator app). Default is **off**.

## Settings

1. Enable 2FA on your own account first (Settings → Security).
2. Turn on **Require 2FA for all staff**.
3. The API rejects enforce-on if your own OTP is not enabled (`otp_enforce_requires_own_otp`).

## Staff without 2FA

When `tenant.require_staff_otp` is on and the user has no enabled OTP:

- Auth guard sends them to `/account/security`.
- Most APIs return **403** `otp_enrollment_required`.
- Allowed paths: `/users/me`, `/users/me/otp/*`, logout/refresh/token, health/docs.

After they confirm TOTP (and save recovery codes), they can use the app again.

## Disable vs reset

| Action | When enforce is off | When enforce is on |
|--------|---------------------|--------------------|
| Disable 2FA (password) | Allowed | Blocked (`otp_disable_blocked_enforced`) |
| Reset authenticator (password) | Allowed | Allowed - replaces secret; confirm code again |

## API / schema

- Column: `tenant.require_staff_otp` (boolean, default false). Migration `20261130192400_tenant_require_staff_otp.sql`.
- `PUT /tenant/settings` with `{ "require_staff_otp": true|false }`.
- `GET /users/me/otp/status` includes `require_staff_otp`, `otp_enrollment_required`, `can_disable_otp`.
- `POST /users/me/otp/reset` with `{ "password": "..." }`.

## Tests

```bash
docker compose exec back python3 -m pytest tests/test_require_staff_otp.py -q
```

## Related

- Optional per-user 2FA and disable-with-password: #401
- Recovery codes: #400
- Security notes: [SECURITY-REVIEW.md](SECURITY-REVIEW.md)
