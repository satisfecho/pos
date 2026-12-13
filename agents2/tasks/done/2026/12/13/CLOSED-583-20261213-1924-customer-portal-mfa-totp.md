---
## Closing summary (TOP)

- **What happened:** Issue #583 asked for optional TOTP MFA (plus recovery codes) on end-user `/customer` accounts, separate from staff `User` OTP.
- **What was done:** Shipped Customer-scoped MFA migration/API/portal UI, login OTP challenge, disable-with-password, and docs/handbook updates marking #583 shipped.
- **What was tested:** Migration check, pytest 13 passed, Puppeteer register/login MFA gate, live enroll/login/recovery/disable, staff JWT isolation, docs gate; overall PASS.
- **Why closed:** All criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-13 22:28
---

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

## Test report

1. **Date/time (UTC):** 2026-12-13 22:26:34 start - 22:27:27 end. Log window ~22:26-22:28 UTC.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on branch `development`. `BASE_URL=http://127.0.0.1:14202` (HAProxy). Containers: pos-back, pos-front, pos-haproxy, pos-postgres, pos-redis, pos-ws-bridge.
3. **What was tested:** Migration `20261213200000`, pytest MFA/accounts, Puppeteer customer register/login MFA gate, live enroll/login/recovery/disable, staff JWT isolation + `/customer/me` secret exclusion, docs/handbook gate.
4. **Results:**
   - Migration includes `20261213200000_customer_otp_mfa.sql` applied; `--check` up to date → **PASS**
   - Pytest `test_customer_mfa.py` + `test_customer_accounts.py`: 13 passed → **PASS**
   - Smoke `test-customer-register-login.mjs`: Register/Login/orders empty/MFA gated on unverified email → **PASS**
   - Manual enroll (API against live DB via TestClient in back container): setup→confirm (8 recovery codes once), login 403 `require_otp`, TOTP verify, recovery once then reuse 401, disable with password, login without OTP → **PASS** (no secrets logged)
   - Isolation: staff `otp_pending` on `POST /customer/mfa/verify` → 401; `/customer/me` keys exclude `otp_secret` → **PASS**
   - Docs gate: all listed paths exist; MFA described as shipped (#583 / optional TOTP); ROADMAP not listing MFA as unshipped; handbook EN/ES mention optional 2FA; `docs/testing.md` smoke note → **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** Optional customer MFA behaves as specified: gated until email verify, login challenge with TOTP or one-time recovery, disable with password, and clear separation from staff OTP tokens. Docs and handbook already treat #583 as shipped. Ready for closer to archive and close the issue.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/customer/register
   4. http://127.0.0.1:14202/customer/login
   5. http://127.0.0.1:14202/customer
   6. http://127.0.0.1:14202/api/customer/me (anonymous → 401)
8. **Relevant log excerpts:**
   - Smoke: `POST /customer/token` 200; `GET /customer/mfa/status` 200 (unverified gate path).
   - Live enroll session (TestClient): setup/confirm 200; token 403 require_otp; verify TOTP/recovery 200; recovery reuse 401; staff pending 401; disable 200; token after disable 200.
   - Front logs (15m): no TS/NG build errors related to this window.
