# Owner signup email verify + inactive tenants (#442)

Anti-spam and hygiene for restaurant (tenant owner) signup.

## Reserved email domains (#567)

Public self-serve signup (`POST /register`, `POST /register/provider`, `POST /customer/register`, and WebAuthn owner signup options) rejects reserved / special-use domains that never receive mail (RFC 2606): `example.com`, `example.net`, `example.org`, plus domains whose TLD is `.example`, `.invalid`, `.test`, or `.localhost`. Matching is by whole domain labels (e.g. `myexample.com` is allowed). Response: **400** with code `email_domain_not_allowed`.

## Owner mailbox required (#655)

Public restaurant signup (`POST /register` and passkey owner signup) requires a valid owner email. Missing or blank addresses are rejected. Restaurant profile `Tenant.email` is optional and is **not** collected at register, so a live restaurant can show an empty business email while the owner account still has a mailbox.

Signup validates the optional phone **before** inserting a tenant, and writes the tenant plus owner in one commit. A rejected phone or email must not leave a restaurant with no owner account (platform **No owner email**).

## Same restaurant name, unique owner mailbox (#699)

`Tenant.name` is indexed, not unique. Two restaurants may share a public display name. Owner identity is the mailbox: `User.email` is unique. A second `POST /register` with an email that already has an account returns **400** `email_already_registered` and does not insert another tenant. A retry with a **different** email and the same restaurant name creates a new tenant. Concurrent requests for the same new email roll back the losing insert (unique constraint) and also return `email_already_registered`. The `/register` submit path ignores a second click while a request is in flight.

## Email verification at signup

1. `POST /register` creates the tenant + owner with `email_verified=false`, stores a **SHA-256** hash of a random **six-digit** code, and emails the code (global SMTP). The verification email also states that verifying subscribes the owner to Satisfecho's **monthly feature digest** (unsubscribe anytime).
2. Wizard step **2** on `/register` / `/signup` collects the code → `POST /register/verify-email` `{ email, code }` (also issues an opaque digest unsubscribe token).
3. `POST /register/resend-verification` `{ email }` re-issues a code (no email enumeration). Returns `JSONResponse` so SlowAPI can inject rate-limit headers (`RATE_LIMIT_ENABLED=true`); a bare `dict` would 500 under uvicorn.
4. Staff `POST /token` (and OTP completion) returns **403** `email_verification_required` until the owner is verified. Soft-deleted tenants return **403** `tenant_soft_deleted`.
5. On successful verify, Satisfecho notifies **`PLATFORM_OPERATOR_EMAIL`** (same mailbox as `/platform` login).

Code lifetime: `OWNER_SIGNUP_VERIFICATION_EXPIRE_MINUTES` (default 30). Local smokes may set `OWNER_SIGNUP_FIXED_CODE` (ignored when `PRODUCTION=true`).

## Inactive tenant housekeeping

| Stage | When | Action |
|-------|------|--------|
| Warning | Owner `last_login_at` (or tenant `created_at` if never logged in) older than **30 days** | Email owner; set `inactivity_warning_sent_at` |
| Soft-delete | Warning aged **7+ days** and still inactive | Set `soft_deleted_at`, `hard_delete_after` = soft + **60 days**; block login |
| Hard-delete | `hard_delete_after` reached | `delete_tenant_cascade` + upload cleanup (no legal retention) |

Owner login clears `inactivity_warning_sent_at` (cancels the clock). Demo tenant **id 1** is skipped unless `--include-demo`.

```bash
docker compose exec back python -m app.seeds.inactive_tenant_housekeeping --dry-run
./scripts/inactive-tenant-housekeeping-on-server.sh
```

Cron notes: [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md) § Inactive tenant housekeeping.

## Related

- Guided signup / paywall: [0052-saas-signup-paywall.md](0052-saas-signup-paywall.md)
- Platform operator: [0059-platform-operator-portal.md](0059-platform-operator-portal.md)
- Signup congratulations mail (2 days after join): [0133-signup-congratulations-email.md](0133-signup-congratulations-email.md)
- End-user customer verify (separate tables): [0002-customer-features-plan.md](0002-customer-features-plan.md)
