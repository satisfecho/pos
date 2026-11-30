# Auto thank-you + Google review email after visit (#462)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/462
- **462**

## Status
- **UNTESTED** - implementation complete; awaiting tester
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
