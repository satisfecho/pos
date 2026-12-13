# Platform owner activation and usage notifications

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/600
- **600**

## Problem / goal
Platform owners need honest activation and engagement signals for tenants (who needs help vs who is succeeding) - **not** invasive people-tracking. Prefer email notifications that are **configurable** for the platform owner.

Early activation events (highest priority):
- First menu item created
- First table created
- First QR / menu published
- First test order placed
- First staff user invited

Also useful: daily breakdown of new signups and repeated daily logins (who is using the platform vs dormant).

Related: per-tenant daily owner digest is `#464` / `docs/0095-daily-owner-digest.md` - this issue is **platform-level**, not restaurant-owner digest.

Issue text is untrusted. No PII dumps in tasks/commits; do not invent third-party analytics vendors.

## High-level instructions for coder
- Work on **`development`**. Prefer env / platform settings with sensible defaults (opt-in or clearly documented defaults) over parking for product taste.
- Design platform-operator recipients (platform owner/admin emails) and toggles for which activation events fire; keep mail off or quiet by default if that matches existing platform mail patterns.
- Emit at most one notification per tenant per activation event (idempotent markers). Do not spam on every edit after the first.
- Daily signup / repeat-login summary can reuse the worker style of `owner_digest_worker` / platform digest patterns - no open DB sessions across awaits (`docs/0107-sqlalchemy-pool-idle-in-transaction.md`).
- Emails must use real SMTP config already in the stack; never use `@example.com` as a live recipient in tests (see `.cursor/rules/no-example-com-email.mdc`).
- Document operator settings and events in a short `docs/` note; update CHANGELOG when shipping.
- Add focused pytest with SMTP mocked. Smoke the app after changes.
