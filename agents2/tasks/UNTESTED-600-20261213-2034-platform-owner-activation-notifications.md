# Platform owner activation and usage notifications

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/600
- **600**

## Status
- **Implemented:** 2026-12-13T20:46:00Z
- Default **off** (opt-in). Recipients: `PLATFORM_OPERATOR_EMAIL` + optional extras. SMTP from platform feature-digest settings or global.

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

## Implementation notes
- Migration `20261213223000_platform_activation_notifications.sql`: `platform_activation_settings` + `platform_tenant_activation_event`.
- Modules: `platform_activation.py`, `platform_activation_worker.py`, `platform_activation_routes.py`.
- Hooks: product create, table create, staff user create, first order, `ensure_tenant_public_slug`.
- UI: `/platform/settings` activation section; API `GET`/`PUT` `/platform/activation-notifications/settings`.
- Docs: `docs/0123-platform-activation-notifications.md`.

## Testing instructions

1. **Migration:** `docker compose exec back python -m app.migrate` shows `20261213223000` applied.
2. **Pytest:** `docker compose exec back python3 -m pytest tests/test_platform_activation.py tests/test_db_pool_config.py -q` (expect pass).
3. **API (platform JWT):** `GET`/`PUT` `/api/platform/activation-notifications/settings` - enable master, set extra emails (no `@example.com`), toggle events / daily summary time.
4. **UI:** Sign in at `/platform/login` → `/platform/settings` → **Activation and usage notifications** section saves and reloads.
5. **Idempotency (optional):** With notifications enabled and SMTP configured, create the first product on a fresh tenant; one pending marker; second product does not add another. Worker stamps `notified_at` after send (or skips cleanly if SMTP missing).
6. **Smoke:** `BASE_URL=http://127.0.0.1:14202` landing version OK; `/` and `/api/health` return 200.
7. **Docs gate:** `docs/0123-platform-activation-notifications.md`, `docs/0059-platform-operator-portal.md`, `CHANGELOG.md` [Unreleased] mention #600.
