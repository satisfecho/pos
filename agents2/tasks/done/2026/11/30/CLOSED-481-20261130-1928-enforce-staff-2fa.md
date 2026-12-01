---
## Closing summary (TOP)

- **What happened:** Tenant-level staff 2FA enforcement (`require_staff_otp`) was implemented and verified for issue #481.
- **What was done:** Owner/admin Security toggle, enrollment gate for staff without TOTP, disable blocked while enforced (reset with password allowed), docs and pytest; work on `development`.
- **What was tested:** pytest `test_require_staff_otp.py` (5 passed); owner enforce gate; staff API/UI enrollment redirect; disable blocked / reset+confirm; enforce-off disable - overall PASS.
- **Why closed:** All testing criteria passed; ready to archive.
- **Closed at (UTC):** 2026-11-30 20:22
---

# Enforce staff 2FA (#481)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/481
- **481**

## Status
- **CLOSED** - verification PASS
- **Started:** 2026-11-30T19:24:00Z
- **Implemented:** 2026-11-30T19:28:00Z
- **Verified:** 2026-11-30T20:21:00Z

## Problem / goal
Owner/admin can require all tenant staff to use TOTP. Follow-up from #401.

## High-level instructions for coder
- Tenant `require_staff_otp` (default false); Settings → Security toggle.
- Owner cannot enable until own OTP is on.
- Staff without OTP: `/account/security` + API enrollment whitelist.
- When enforced: disable blocked; reset with password allowed.
- Docs + pytest. Work on **`development`**.

## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_require_staff_otp.py -q`
2. As owner without OTP: turn on Require 2FA → error; enable own OTP; toggle succeeds.
3. As staff without OTP (tenant enforce on): login → redirected to `/account/security`; enable OTP; then dashboard works.
4. With enforce on: Disable 2FA hidden/blocked; Reset with password shows new secret; confirm to re-enable.
5. Turn enforce off: Disable with password works again.

## Test report

- **Date/time (UTC):** 2026-11-30T20:16:06Z start; finished ~2026-11-30T20:21:18Z. Log window: last ~30m on `pos-front` / `pos-back`.
- **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202` (HAProxy). Pytest via `docker compose exec back`. Live API via FastAPI `TestClient` against running DB. Browser via `ghcr.io/puppeteer/puppeteer:23.11.1` (host Chromium broken: ProcessSingleton socket dir). Isolated tenant users (cleaned after). Minted `access_token` cookies for UI (login captcha after prior failed demo login).
- **What was tested:** pytest `tests/test_require_staff_otp.py`; owner enforce gate; staff enrollment API + `/account/security` redirect; disable blocked / reset+confirm; enforce off then disable; Settings Security toggle UI.

### Results
1. **pytest `test_require_staff_otp.py`:** **PASS** - `5 passed` in ~2.55s.
2. **Owner without OTP cannot enable Require 2FA; after own OTP, toggle succeeds:** **PASS** - `PUT /tenant/settings` → 400 `otp_enforce_requires_own_otp`; after setup+confirm → 200 `require_staff_otp=true`.
3. **Staff without OTP redirected to `/account/security`; after enroll, APIs work:** **PASS** - `/orders` 403 `otp_enrollment_required`; otp status enrollment flags true; after enroll `/orders` 200. Browser: `/dashboard` and `/settings` → `/account/security`.
4. **Enforce on: Disable hidden/blocked; Reset with password then confirm:** **PASS** - disable API 403 `otp_disable_blocked_enforced`; reset 200 with secret; confirm 200. UI: disable controls hidden; reset fields present; require-staff toggle checked.
5. **Enforce off: Disable with password works:** **PASS** - set `require_staff_otp=false` then `POST /users/me/otp/disable` → 200 `otp_enabled=false`.

- **Overall:** **PASS**
- **Product owner feedback:** Staff 2FA enforce behaves as specified: owners must enroll first, staff are gated to security until TOTP is on, and disable is correctly replaced by reset while the policy is on. Ready for closer archive; no product defects found on this scope.
- **URLs tested:**
  1. http://127.0.0.1:14202/dashboard → http://127.0.0.1:14202/account/security
  2. http://127.0.0.1:14202/settings → http://127.0.0.1:14202/account/security (staff)
  3. http://127.0.0.1:14202/settings (owner; Security toggle / reset UI)
  4. http://127.0.0.1:14202/api/health (200)
- **Contrast check:** N/A - no colour/branding chrome changes in this task.
- **Relevant log excerpts:**
  - pytest: `5 passed, 1 warning in 2.55s`
  - back: migration `20261130192400_tenant_require_staff_otp.sql` applied; `GET /users/me/otp/status` 200 during browser checks; staff `/orders` 403 then 200 after enroll (live script).
  - Note: `pos-front` showed unrelated concurrent TS errors (~20:13Z onboarding/settings) outside #481; #481 UI still loaded and passed in Puppeteer at ~20:21Z. App `/` returned 200.
