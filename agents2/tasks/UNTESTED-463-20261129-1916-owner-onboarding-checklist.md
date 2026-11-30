# Owner onboarding checklist (#463)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/463
- **463**

## Status
- **UNTESTED** - implementation complete; awaiting tester
- **Human decisions posted:** 2026-11-29 on #463 (Decision comment). Prefer **tenant Settings** whenever a behavior can vary by restaurant.

## Problem / goal
Owner onboarding checklist. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/463 end to end.
- Follow the **Decision (human)** comment on the issue (answers + configurability).
- If something can vary by restaurant, make it a **tenant Setting** (safe default). Do not hard-code policy.
- Work on **`development`**. Update docs + CHANGELOG. Add tests/smoke as fits the slice.
- Do not commit secrets. Do not use `@example.com` as a mail recipient in tests.

## What was implemented
- Migration: `user.onboarding_checklist_dismissed_at`, `tenant.cash_only_payments_ack`
- Module `back/app/onboarding_checklist.py` + API:
  - `GET /tenant/onboarding-checklist`
  - `POST /users/me/onboarding-checklist/dismiss|undismiss`
- Staff home checklist card (owner/admin); Settings → Setup section; cash-only ack on Payments + Setup
- Docs: `docs/0103-owner-onboarding-checklist.md`; CHANGELOG; i18n all locales
- Tests: `back/tests/test_onboarding_checklist.py` (4 passed)

## Testing instructions
1. Log in as owner/admin on `development` (e.g. http://127.0.0.1:4202). Open `/dashboard` - setup checklist should show if critical items incomplete and not dismissed (`data-testid=onboarding-checklist-home`).
2. Click items: SMTP → Settings `#email`, products → `/products`, payments → `#payments`, optional → `#contact`.
3. Open `/settings#setup` - same list; toggle **Cash-only is OK**, Save; payments item should go green after reload.
4. Dismiss from home; confirm card hidden; undismiss from Setup → show on home again.
5. Waiter must get 403 on `GET /tenant/onboarding-checklist`.
6. Backend: `docker compose exec back python3 -m pytest tests/test_onboarding_checklist.py -q`
7. Optional: `BASE_URL=http://127.0.0.1:4202 npm run test:landing-version --prefix front`
