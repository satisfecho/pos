# Signup congratulations email (#658)

Platform operators can automatically congratulate **verified restaurant owners** two days after public tenant signup. This is separate from the monthly feature digest ([0093](0093-platform-feature-digest.md)) and activation mail to operators ([0123](0123-platform-activation-notifications.md)).

## Defaults

| Setting | Default |
|---------|---------|
| Enabled | **On** |
| Delay | **2 days** after `Tenant.created_at` |
| CC | `ralf.roeber@amvara.de` (configurable; blank disables CC) |
| Locale | Tenant `default_language`, else **English** |
| SMTP | Platform mail settings (`/platform/feature-digest`) or global `SMTP_*` |

Existing restaurants created before the feature window (`eligible_from`, set at first deploy to about two days earlier) are not mailed. Demo tenant **id 1**, soft-deleted tenants, unverified owners, and owners without a usable email are skipped. Customer-portal accounts are out of scope.

## Templates

Operators edit per-language subject and HTML body at `/platform/signup-congrats`. Built-in defaults exist for every shipped language (`en`, `es`, `ar`, `ca`, `de`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`). Placeholders: `{{owner_name}}`, `{{restaurant_name}}`, `{{login_url}}`. Saved templates persist in the database so copy can change without a deploy.

## Send log

Each tenant has at most one `platform_signup_congrats_log` row (unique `tenant_id`). Status is `pending`, `sent`, or `failed`. A successful send is never repeated. Failed SMTP stays retryable after a one-hour backoff from the last failure, so a down mail host is not retried on every 5-minute tick. After the backoff the worker tries again. A tick stops after the first SMTP failure so remaining due tenants wait for a later run.

Platform SMTP uses the same send path as other platform mail: try `platform_mail_settings` (or global `SMTP_*` when platform credentials are empty), then global primary SMTP when that host differs, then optional `SMTP_FALLBACK_*`. Tenant Settings SMTP is unchanged.

A background worker (same family as activation / feature digest) runs about every 5 minutes. The register request does not send this mail. Each tick selects up to **40** due tenants. Already-sent rows, failed rows still inside the one-hour backoff, unverified owners, owners without a usable email, the demo tenant, soft-deleted tenants, tenants before `eligible_from`, and tenants younger than the delay are excluded **before** that batch cap, so later verified signups are still selected after the oldest restaurants in the window have been mailed or skipped.

## Operator UI / API

- UI: `/platform/signup-congrats` (dashboard link)
- `GET`/`PUT` `/platform/signup-congrats/settings`
- `GET` `/platform/signup-congrats/templates`
- `PUT` `/platform/signup-congrats/templates/{locale}`
- `POST` `/platform/signup-congrats/templates/{locale}/reset`
- `GET` `/platform/signup-congrats/log`

## Related

- [0059-platform-operator-portal.md](0059-platform-operator-portal.md)
- [0088-owner-signup-email-verify-inactive-tenants.md](0088-owner-signup-email-verify-inactive-tenants.md)
- [0093-platform-feature-digest.md](0093-platform-feature-digest.md)
