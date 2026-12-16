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
