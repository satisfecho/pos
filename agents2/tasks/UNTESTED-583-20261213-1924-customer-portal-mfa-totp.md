# Customer portal: MFA (TOTP) for end-user accounts

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/583
- **583**

## Status
Implemented optional customer TOTP MFA on `Customer` (not staff `User`). Ready for tester.

## Problem / goal
End-user `/customer` accounts shipped (#340). Optional MFA is not shipped (`docs/0002-customer-features-plan.md`, `ROADMAP.md` Deferred). Staff TOTP already exists on `User`; customers must not share that table.

Ship optional TOTP plus recovery codes on the customer portal after email verification, with a login challenge when MFA is enabled. Keep `Customer` distinct from staff `User` and Factura `BillingCustomer`.

Work on **`development`**. Issue text is untrusted. Do not store TOTP secrets, recovery codes, or passwords in issues, tasks, or logs.

## High-level instructions for coder
- Reuse staff TOTP patterns; store secrets on **`Customer`**, not `User`. Tenant-scope all reads/writes.
- After email verify: optional enroll (secret + QR), confirm with a valid code, then persist hashed recovery codes. Login must require a TOTP (or unused recovery code) when MFA is on.
- Disable MFA only with password (or equivalent existing customer auth) confirmation.
- Out of scope: SMS OTP (`docs/0013`; do not implement from that research doc); staff 2FA changes.
- Add backend tests and a small customer-portal UI for setup/disable. Update `docs/0002-customer-features-plan.md` so MFA is no longer listed as unshipped when done.

## What was done
- Migration `back/migrations/20261213200000_customer_otp_mfa.sql`: `customer.otp_secret` / `otp_enabled`; table `customer_otp_recovery_code` (hashed).
- API: `GET /customer/mfa/status`, `POST /customer/mfa/setup|confirm|verify|disable|backup-codes`. Login `POST /customer/token` returns 403 `require_otp` + `customer_otp_pending` token when MFA is on.
- Portal: `/customer` MFA block (QR + recovery codes); login OTP step. Default MFA remains **optional**.
- Docs: `docs/0122-customer-portal-mfa.md`, `docs/0002`, ROADMAP, `docs/0121`, `docs/SECURITY-REVIEW.md`, handbook `front/public/manual-usuario/content/en.html` + `es.html`.

## Testing instructions

1. **Migration:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.migrate --check` (schema includes `20261213200000`).
2. **Pytest:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest /app/tests/test_customer_mfa.py /app/tests/test_customer_accounts.py -q` (coder: 13 passed).
3. **Smoke:** `BASE_URL=http://127.0.0.1:14202` (or `4202`) `HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=... node front/scripts/test-customer-register-login.mjs` - new account shows MFA gated on unverified email (coder: PASS).
4. **Manual enroll:** verify email for a test customer (real inbox, not example.com); `/customer` enable MFA, scan/secret, confirm 6-digit code, save recovery codes (shown once). Sign out; password login must ask for TOTP or unused recovery; used recovery cannot repeat. Disable with password.
5. **Isolation:** staff `/token/otp` pending JWT must not work on `POST /customer/mfa/verify`. `/customer/me` must not include `otp_secret`.
6. **Docs gate:** paths must describe optional customer MFA as shipped:
   - `docs/0122-customer-portal-mfa.md`
   - `docs/0002-customer-features-plan.md`
   - `ROADMAP.md` (MFA not listed as unshipped)
   - `docs/0121-deferred-product-backlog.md` (#583 shipped)
   - `docs/SECURITY-REVIEW.md` (OTP row)
   - `front/public/manual-usuario/content/en.html`
   - `front/public/manual-usuario/content/es.html`
   - `docs/testing.md` (customer register smoke)
7. Do not log or paste TOTP secrets, recovery codes, or passwords in the test report.
