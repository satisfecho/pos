# Extract auth / OTP / onboarding HTTP from main.py (slice 14)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/648
- **648**

## Problem / goal
Continue `docs/0124-reduce-main-py-size.md` after slice 13 (#647 tenant settings). Move auth / register / token / OTP / password-reset / refresh / onboarding-checklist HTTP handlers from `back/app/main.py` into `auth_routes.py` (~1,000 lines). Cookie and security sensitive — no URL, auth, or behaviour change.

## High-level instructions for coder
- Work on **`development`**. Sync before editing (`./scripts/git-sync-development.sh`).
- Extract register / token / OTP / password-reset / refresh / onboarding-checklist HTTP handlers into `back/app/auth_routes.py` (or equivalent) with identical paths and auth behaviour.
- Keep app bootstrap, middleware, health, and thin `include_router` wiring in `main.py`.
- Follow extraction rules in `docs/0124-reduce-main-py-size.md` (APIRouter, deps from security/permissions/db — not from `main`).
- Update the inventory section of `docs/0124-reduce-main-py-size.md` for slice 14.
- Out of scope: slices 15+ (reservations, orders).
- Regression-test login / OTP / onboarding flows (existing pytest + health smoke). No behaviour change.
- Do not paste secrets, tokens, or `.env` into the task file or commits.

## Status
- Implemented on `development` (slice 14).
- Moved register / token / OTP / password-reset / refresh / logout / captcha / ws-token / users/me / onboarding-checklist (+ starter products) into `back/app/auth_routes.py`.
- Wired `app.include_router(auth_router)` in `main.py`.
- Updated `docs/0124-reduce-main-py-size.md` inventory + fourteenth-slice notes.
- `main.py` ~9,359 lines (~114 `@app` handlers remaining).

**Delivery:** complete

## Testing instructions

1. Health: `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health` → `200` (or local HAProxy port).
2. OpenAPI spot-check: `/api/openapi.json` still lists `/register`, `/token`, `/token/otp`, `/password-reset/request`, `/refresh`, `/users/me`, `/users/me/otp/status`, `/tenant/onboarding-checklist`, `/logout`, `/captcha/challenge`.
3. Pytest (in back container):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python3 -m pytest \
  tests/test_password_reset.py \
  tests/test_refresh_token_rotation.py \
  tests/test_login_captcha.py \
  tests/test_login_events.py \
  tests/test_otp_recovery_codes.py \
  tests/test_otp_disable_password.py \
  tests/test_require_staff_otp.py \
  tests/test_owner_signup_verify.py \
  tests/test_register_reserved_email_domains.py \
  tests/test_onboarding.py \
  tests/test_onboarding_checklist.py \
  -q
```

Expected: all passed (48 passed when shipped).

4. Docs gate: `docs/0124-reduce-main-py-size.md` shows slice 14 **Done** and auth row under inventory.

**Coder verify (2026-12-16):** health 200; OpenAPI paths present; 48 pytest passed.
