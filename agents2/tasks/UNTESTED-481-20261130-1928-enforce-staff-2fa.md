# Enforce staff 2FA (#481)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/481
- **481**

## Status
- **UNTESTED** - implementation done; ready for tester
- **Started:** 2026-11-30T19:24:00Z
- **Implemented:** 2026-11-30T19:28:00Z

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
