# Auto thank-you + Google review email after visit (#462)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/462
- **462**

## Status
- **FEAT** - ready for feature coder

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
