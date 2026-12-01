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

## Lockout recovery (ops)

If the authenticator was overwritten and recovery codes are lost, an operator with host DB access can clear OTP for that user (password login works again; user re-enrolls in Settings → Security):

1. Prefer a saved **recovery code** at `POST /token/otp` first (`XXXX-XXXX`).
2. Otherwise clear on the host (example email only; do not paste secrets into tasks/commits):

```bash
docker compose exec -T back python - <<'PY'
from sqlmodel import Session, select
from app.db import engine
from app import models, otp_recovery
email = "user@domain.example"
with Session(engine) as s:
    u = s.exec(select(models.User).where(models.User.email == email)).first()
    assert u, "user not found"
    otp_recovery.delete_recovery_codes_for_user(s, u.id)
    u.otp_secret = None
    u.otp_enabled = False
    s.add(u)
    s.commit()
    print("otp_cleared", u.id, u.email)
PY
```

3. User signs in with password only, then enables 2FA again and **saves the new recovery codes**.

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
