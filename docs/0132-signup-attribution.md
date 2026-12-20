# Signup attribution (/platform)

**Date:** 2026-12-17

## Goal

Show where restaurant owners come from when they sign up on `/register`, on the platform portal at `/platform`.

## Capture (app, not access logs)

1. On first public page load, the front stores a **first-touch** blob in `localStorage` for 30 days (`front/src/app/shared/signup-attribution.ts`): referrer host, `utm_source` / `utm_medium` / `utm_campaign`, landing path.
   Landing path is **path-only**: query string and fragment are dropped (UTM fields are stored separately). Guest capability path segments (`/menu/...`, `/display/...`, `/loyalty/card/...`) are redacted before localStorage, visit insert, and tenant persist. Platform tenant detail sanitizes stored values on read so older rows do not display tokens.
2. `/register` posts that blob once per session to `POST /public/register-visit` (anonymous visit row).
3. `POST /register` accepts the same fields as query params and stores them on the new (or virgin-bootstrap) tenant.

## Storage

Tenant columns: `signup_referrer_host`, `signup_utm_source`, `signup_utm_medium`, `signup_utm_campaign`, `signup_landing_path`, `signup_source_category`.

Table `register_page_visit`: anonymous hits (no PII). Retention **90 days**; pruned during inactive-tenant housekeeping.

Categories: `direct`, `search`, `social`, `other`, `unknown` (see `back/app/signup_attribution.py`).

## Platform UI

- `GET /platform/signup-attribution?days=7|30|90`
- Dashboard: category bars, sources table, top referrers, visits + conversion.
- Tenants grid: filter by signup source / referrer.
- Tenant detail: landing path + UTMs + referrer + category.

## Out of scope

Customer, provider, and courier signup attribution. HAProxy log scraping.

## Inactive tenant email (tenant 394)

Policy (#442): warning email only after **30 days** with no owner login (or never logged in since `created_at`). Soft-delete 7 days after the warning; hard-delete 60 days after soft-delete. Documented cron: daily `inactive-tenant-housekeeping-on-server.sh` (04:25 UTC on amvara9).

### Production check (2026-12-17)

| Field | Value |
|-------|-------|
| Tenant | 394 Amvara Test Demo |
| `created_at` | 2026-11-13 09:26 UTC (~34 days) |
| Owner `last_login_at` | 2026-11-13 09:27 UTC (~34 days) |
| `inactivity_warning_sent_at` | null |
| `soft_deleted_at` | null |
| Dry-run would warn | yes (394 in `warned` list) |

**Why no email:** the tenant is past the 30-day inactivity threshold, but the **host cron is not installed** on amvara9 (no `inactive-tenant-housekeeping` crontab line; no `/var/log/pos-inactive-tenant-housekeeping.log`). Housekeeping never ran, so no warning was sent. Local notebook DB has no tenant 394.

To enable: add the crontab from `docs/0001-ci-cd-amvara9.md` (section Inactive tenant housekeeping), then run once without `--dry-run` if you want to send due warnings immediately.
