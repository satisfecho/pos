---
## Closing summary (TOP)

- **What happened:** Owner onboarding checklist for SMTP, payments, menu, and review/contact setup was implemented and verified.
- **What was done:** Tenant/user checklist API, staff home + Settings Setup UI, cash-only ack, i18n, docs, and pytest coverage landed on development.
- **What was tested:** Dashboard/Setup UI, cash-only ack, dismiss/undismiss, waiter 403, 4 pytest cases, and landing smoke - all PASS.
- **Why closed:** All criteria passed; tester overall PASS with product-owner ready-for-archive note.
- **Closed at (UTC):** 2026-11-30 23:21
---

# Owner onboarding checklist (#463)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/463
- **463**

## Status
- **CLOSED** - verification PASS (tester 2026-11-30)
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

## Test report

1. **Date/time (UTC):** start `2026-11-30T23:16:33Z`, end `2026-11-30T23:21:07Z`. Log window: `pos-back` / `pos-front` since ~23:16Z.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `564e40929`. Puppeteer via `pos-node-chrome:local` (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium`). Temporary owner/waiter users created in tenant 1 for auth (host DEMO_LOGIN user absent on this DB). Auth is cookie-based (`POST /token` sets `access_token` HttpOnly cookie).
3. **What was tested:** Dashboard checklist visibility + item links; Settings → Setup list; cash-only ack → payments done; UI dismiss/undismiss; waiter 403; pytest; landing version smoke; contrast via design tokens on checklist card.
4. **Results:**
   - Dashboard checklist when critical incomplete: **PASS** - `data-testid=onboarding-checklist-home` present with `show_on_home=true` (payments incomplete).
   - Item links (SMTP/products/payments/optional): **PASS** - hrefs `/settings#email`, `/products`, `/settings#payments`, `/settings#contact`; deep routes also load after criticals complete.
   - Settings `#setup` list + cash-only ack: **PASS** - setup section/checklist present; after toggle+save `payments.done=true` and `cash_only_payments_ack=true`.
   - Dismiss home / undismiss Setup: **PASS** - UI dismiss hides card (`dismissed=true`); undismiss restores card when payments incomplete.
   - Waiter `GET /tenant/onboarding-checklist`: **PASS** - HTTP 403.
   - Pytest `tests/test_onboarding_checklist.py`: **PASS** - 4 passed.
   - Landing smoke: **PASS** - version footer `2.1.210` + demo restaurant card.
   - Contrast (UI tokens): **PASS** - checklist uses `--color-text` / `--color-text-muted` on `--color-surface` (no custom low-contrast colours).
5. **Overall:** **PASS**
6. **Product owner feedback:** Checklist is easy to find on home and Setup, links land on the right settings sections, and cash-only ack correctly clears the payments gap. Dismiss is per-user and reversible from Setup as designed. Ready for closer archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings#setup
   4. http://127.0.0.1:14202/settings#email
   5. http://127.0.0.1:14202/products
   6. http://127.0.0.1:14202/settings#payments
   7. http://127.0.0.1:14202/settings#contact
   8. http://127.0.0.1:14202/
8. **Relevant log excerpts:**
   - `GET /tenant/onboarding-checklist` → 200 (owner), 403 (waiter)
   - `POST /users/me/onboarding-checklist/dismiss|undismiss` → 200
   - `pytest … test_onboarding_checklist.py` → `4 passed`
   - `pos-front`: `Application bundle generation complete` (no onboarding-related TS errors in window; unrelated earlier floor-surcharge flicker already cleared)
