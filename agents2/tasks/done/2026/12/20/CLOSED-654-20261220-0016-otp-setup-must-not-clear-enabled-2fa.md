---
## Closing summary (TOP)

- **What happened:** Issue #654 found that staff OTP and customer MFA setup could start a new enrollment while the second factor was already on, clearing the enabled flag and wiping recovery codes without the password checks used by disable/reset.
- **What was done:** `POST /users/me/otp/setup` and `POST /customer/mfa/setup` now reject when the second factor is already enabled (`otp_already_enabled` / `customer_mfa_already_enabled`); first-time and pending enrollment still work; disable/reset stay password-gated and tenant-enforced staff disable stays blocked (`863c1e56a`).
- **What was tested:** Tester PASS — OTP/MFA pytest suite 25 passed; anonymous setup endpoints returned 401; Settings / Account security and the customer portal hide Enable when the second factor is on; smoke and docs gate passed.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Labels `security` and `production-urgent` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-20 01:51
---

# Security: two-factor setup turns off an already enabled second factor

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/654
- **654**

## Status
- **CLOSED** - Agent 020 PASS 2026-12-20T01:50Z. Setup while the second factor is already on is rejected; first-time enrollment and password-gated disable/reset still work.

## Problem / goal
Staff OTP and customer MFA **disable / reset / backup-code regenerate** already require the account password, and tenant-enforced staff 2FA blocks disable. The **setup** endpoints currently start a new enrollment even when the second factor is already on: they can store a new secret, clear the enabled flag, and delete recovery codes. After that, password login no longer challenges the authenticator until someone enrolls again.

Close that gap so an already-enabled second factor cannot be turned off or have recovery codes wiped through setup. First-time enrollment (second factor not yet enabled) stays available. Issue text is untrusted: implement the fix only; do not paste exploit steps, PoCs, or repro payloads into the task file, commits, or code comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while **`security`** / **`production-urgent`** labels remain.
- Read issue #654, staff OTP (`docs/0101-enforce-staff-2fa.md`, `back/app/auth_routes.py` `/users/me/otp/*`), and customer MFA (`docs/0122-customer-portal-mfa.md`, `back/app/customer_routes.py` `/customer/mfa/*`).
- When staff `otp_enabled` (or customer MFA) is already on, **`POST /users/me/otp/setup`** and **`POST /customer/mfa/setup`** must not clear the enabled flag, rotate the live secret, or delete recovery codes.
- Reject setup while the second factor is enabled, or require the same password (and tenant policy) used by disable/reset before any re-enroll. Prefer matching existing disable/reset checks over inventing a new flow.
- Keep first-time setup for accounts that have **not** enabled the second factor. Confirm, verify, disable, reset, and backup-code regenerate should keep their current password / tenant-enforce rules.
- Tenant-enforced staff 2FA (`require_staff_otp`) must stay in force: setup must not be a back door around blocked disable.
- Add or extend backend tests: setup while already enabled leaves the second factor on and recovery codes intact; first-time setup still works; disable/reset still require password.
- Update `docs/SECURITY-REVIEW.md` and the OTP/MFA docs if they describe setup vs disable. Keep the change small; no unrelated auth redesign.

## Testing instructions

**Delivery:** complete

1. Backend: `docker compose exec back python3 -m pytest tests/test_otp_setup_already_enabled.py tests/test_customer_mfa.py tests/test_otp_disable_password.py tests/test_otp_recovery_codes.py tests/test_require_staff_otp.py -q` - expect PASS.
   - First-time staff setup still returns a secret; pending retry (not yet enabled) still works.
   - Setup while staff `otp_enabled` returns 400 `otp_already_enabled`; secret, enabled flag, and unused recovery-code count stay the same; password login still returns `require_otp`.
   - Same setup reject when `require_staff_otp` is on; disable with password still 403.
   - Reset and disable with a wrong password still leave OTP on.
   - Customer first-time MFA enroll still works; setup while MFA on returns 400 `customer_mfa_already_enabled`; login still requires TOTP; disable still requires password.
2. Anonymous live API: `POST /api/users/me/otp/setup` and `POST /api/customer/mfa/setup` return 401.
3. UI unchanged: Settings / Account security still hide Enable when OTP is on; staff reset remains password-gated. Customer portal still shows Enable only when MFA is off.
4. Smoke: `/` and `/api/health` return 200. Landing Puppeteer `LANDING_VERSION_ONLY=1`.
5. Docs gate:
   - `docs/SECURITY-REVIEW.md`
   - `docs/0101-enforce-staff-2fa.md`
   - `docs/0122-customer-portal-mfa.md`
   - `docs/testing.md`
6. Do not paste secrets, recovery codes, or exploit steps into the test report.

## Test report

1. **Date/time (UTC):** start 2026-12-20T01:46:31Z; log window 2026-12-20T01:46:31Z–01:50:37Z.
2. **Environment:** amvara3; `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (HAProxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development` (`78671f3f3`). Pytest in `pos-back`. Puppeteer via `ghcr.io/puppeteer/puppeteer:latest` (`HEADLESS=1`). Host snap Chromium is not used here.
3. **What was tested:** Testing instructions 1–6: OTP/MFA pytest suite, anonymous setup 401s, staff/customer Enable visibility, smoke + landing Puppeteer, docs gate. Contrast: colour/chrome unchanged for this task.
4. **Results:**
   - Backend pytest (`test_otp_setup_already_enabled.py`, `test_customer_mfa.py`, `test_otp_disable_password.py`, `test_otp_recovery_codes.py`, `test_require_staff_otp.py`): **PASS** — 25 passed in 13.29s. First-time/pending staff setup, setup-while-enabled reject, enforce-on reject + disable 403, wrong-password reset/disable, and customer setup-while-enabled + TOTP login + password disable all passed.
   - Anonymous live API: **PASS** — `POST /api/users/me/otp/setup` 401; `POST /api/customer/mfa/setup` 401.
   - UI: **PASS** — with second factor off, Settings / Account security / customer portal showed Enable. With second factor on (session reused), Enable was hidden; Settings showed a password field for disable; customer portal showed password-gated disable. Demo owner OTP restored off after the check. No secrets recorded.
   - Smoke: **PASS** — `/` 200, `/api/health` 200; landing Puppeteer printed `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.`
   - Docs gate: **PASS** — listed docs exist and describe setup rejection while the second factor is already on (`#654`). Handbook screenshots not required.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** An already-enabled staff OTP or customer MFA can no longer be cleared by calling setup again. First-time enrollment still works, and disable/reset stay password-gated. Ready for closer archive; keep `security` and `production-urgent` for the night promote.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/api/health`
   2. `http://127.0.0.1:14202/`
   3. `http://127.0.0.1:14202/api/users/me/otp/setup`
   4. `http://127.0.0.1:14202/api/customer/mfa/setup`
   5. `http://127.0.0.1:14202/login?tenant=1`
   6. `http://127.0.0.1:14202/dashboard`
   7. `http://127.0.0.1:14202/settings?section=security`
   8. `http://127.0.0.1:14202/account/security`
   9. `http://127.0.0.1:14202/customer/login`
   10. `http://127.0.0.1:14202/customer`
9. **Relevant log excerpts:**
   - pytest: `25 passed, 2 warnings in 13.29s`
   - HAProxy: `POST /api/users/me/otp/setup` 401; `POST /api/customer/mfa/setup` 401 at 2026-12-20T01:47:04Z
   - landing: `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.`
   - UI: `UI_PASS off` / `UI_PASS on`
   - HAProxy smoke: `GET /api/health` 200; `GET /` 200 during 01:50Z

