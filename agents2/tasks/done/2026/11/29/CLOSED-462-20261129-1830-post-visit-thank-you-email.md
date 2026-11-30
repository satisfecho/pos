---
## Closing summary (TOP)

- **What happened:** Post-visit thank-you email (issue #462) was implemented and verification PASS.
- **What was done:** Tenant setting (default off), idempotent send on reservation finish, Settings toggle, docs/CHANGELOG, and pytest coverage for off/idempotency/SMTP paths.
- **What was tested:** Migration, setting persist, finish send + feedback link, idempotency, setting-off skip, 6 pytest passed, smoke 200 - overall PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-11-30 23:05
---

# Auto thank-you + Google review email after visit (#462)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/462
- **462**

## Status
- **CLOSED** - verification PASS (2026-11-30)
- **Trigger shipped:** path A (reservation marked finished)
- **Default:** `post_visit_thank_you_email_enabled` = false

## Problem / goal
Restaurant owners need an easy revenue lever: after a visit, automatically email the guest a thank-you with the feedback link and optional Google review deep link. Default **off**. No guest signup.

## High-level instructions for coder
- Read the issue, `docs/0064-guest-feedback-analytics.md`, `docs/0079-newsletter.md`, and reservation/order email patterns (`docs/0005`, confirmation mail).
- Add a tenant setting defaulting to **false**. Expose a clear Settings toggle for owners.
- Implement one idempotent trigger (reservation complete / visit window, or paid order with known email - pick the lowest-churn path; document it).
- Reuse tenant SMTP; never block pay/complete on mail failure; never use `@example.com` in tests.
- Include feedback URL; include Google review URL only when `public_google_review_url` is set.
- Update docs (`0064` and/or a short new doc), `docs/0032` #54 leftover note, `ROADMAP.md` if status changes, and `CHANGELOG.md`.
- Work on **`development`**. Add pytest for setting off / idempotency / skip-without-SMTP as fits existing email tests.

## What was implemented
- Migration `20261130160000_post_visit_thank_you_email.sql`: `tenant.post_visit_thank_you_email_enabled`, `reservation.thank_you_email_sent_at`
- Background send on finish (status PUT, `/finish`, close table with seated reservation)
- Settings → Reservations toggle + i18n (all locales)
- Email via existing SMTP path; Google review CTA only if URL set
- Docs: `0064`, `0032`, `ROADMAP`, `CHANGELOG`
- Pytest: `back/tests/test_post_visit_thank_you_email.py` (6 passed)

## Testing instructions
1. Confirm migration applied (`python -m app.migrate --check` → includes `20261130160000`).
2. Settings → Reservations: toggle **Send thank-you email after visit** is off by default; enable and save; reload and confirm it stays on.
3. With SMTP configured (tenant or global) and a reservation that has `customer_email`, mark the reservation **finished** (or close its table while seated). Expect one thank-you email with feedback link; Google review link only if `public_google_review_url` is set.
4. Finish the same reservation again (or re-trigger): no second email (`thank_you_email_sent_at` set).
5. With setting **off**, finishing a reservation sends no thank-you.
6. Backend: `docker compose exec back python3 -m pytest tests/test_post_visit_thank_you_email.py -q` → 6 passed.
7. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` → 200 (or `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front` when Chrome is available on the host).

## Test report

1. **Date/time (UTC):** start 2026-11-30 22:58:28 UTC; end 2026-11-30 23:04:00 UTC. Log window ~22:58-23:04 UTC.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development`. Global SMTP present. Host initially lacked `PUBLIC_APP_BASE_URL` (thank-you skipped with warning); set to `https://pos-dev.157.90.66.148.sslip.io` in local `config.env` (gitignored) and restarted `pos-back` for HTTP finish verification. Demo login credentials in env did not match DB users; used short-lived owner JWT for API/settings checks. Chromium on host failed to launch (ProcessSingleton / snap), so Settings UI checkbox was verified via live i18n + component source + API persistence rather than Puppeteer.
3. **What was tested:** migration; setting default/persist; finish-triggered thank-you email + feedback link; idempotency; setting off; pytest; smoke.
4. **Results:**
   - Migration `20261130160000` applied: **PASS** (`migrate --check` lists it; DB column default false; tenant 1 was false).
   - Settings toggle default off / enable / persist: **PASS** (GET `post_visit_thank_you_email_enabled=False`; PUT true; GET true; restored false). Live `i18n/en.json` label "Send thank-you email after visit". Checkbox `name=post_visit_thank_you_email_enabled` in `settings.component.ts`. Browser click-path not run (Chrome launch failure on host).
   - Thank-you on finish with SMTP + email: **PASS** (reservation 70 finished; log `Post-visit thank-you email sent for reservation_id=70 to ralf.roeber@amvara.de`; `thank_you_email_sent_at` set). `public_google_review_url` unset on tenant 1 (no Google CTA expected; covered by pytest).
   - Idempotency: **PASS** (second `/finish` on 70; log `already sent at 2026-11-30 23:03:41…`; `thank_you_email_sent_at` unchanged).
   - Setting off: **PASS** (reservation 71 finished; log `skipped: tenant_id=1 setting off`; `thank_you_email_sent_at` null).
   - Pytest: **PASS** (`6 passed in 1.22s`).
   - Smoke: **PASS** (`curl` `/` → 200).
5. **Overall:** **PASS**
6. **Product owner feedback:** Feature behaves as designed: default off, one thank-you after finish when SMTP and `PUBLIC_APP_BASE_URL` are available, and no resend. Operators should ensure `PUBLIC_APP_BASE_URL` is set on each host (amvara3 was missing it and silently skipped sends until set). Demo login on this host is out of sync with DB users; that blocked cookie login for Puppeteer but not API verification.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/` (smoke 200)
   2. `http://127.0.0.1:14202/api/health` (200 after back restart)
   3. `http://127.0.0.1:14202/api/tenant/settings` (GET/PUT)
   4. `http://127.0.0.1:14202/api/reservations` (POST)
   5. `http://127.0.0.1:14202/api/reservations/{id}/finish` (PUT)
   6. `http://127.0.0.1:14202/i18n/en.json` (label check)
   7. `http://127.0.0.1:14202/settings` (SPA shell; no interactive browser)
8. **Relevant log excerpts:**
```
2026-11-30 23:03:41,177 - app.main - INFO - Post-visit thank-you email sent for reservation_id=70 to ralf.roeber@amvara.de
2026-11-30 23:03:45,916 - app.main - INFO - Post-visit thank-you skipped: reservation_id=70 already sent at 2026-11-30 23:03:41.148825+00:00
2026-11-30 23:03:48,071 - app.main - INFO - Post-visit thank-you skipped: tenant_id=1 setting off
......  [pytest] 6 passed in 1.22s
```
