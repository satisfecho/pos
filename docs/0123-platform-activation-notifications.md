# Platform activation and usage notifications (#600)

Platform operators can opt in to email signals when restaurants hit early activation milestones, plus an optional daily signup/login summary. This is **tenant-level** (who needs help vs who is succeeding), not invasive people-tracking.

Related but separate:

- Per-restaurant morning digest: [0095-daily-owner-digest.md](0095-daily-owner-digest.md)
- Monthly feature digest to owners: [0093-platform-feature-digest.md](0093-platform-feature-digest.md)
- Signup verify notify: [0088-owner-signup-email-verify-inactive-tenants.md](0088-owner-signup-email-verify-inactive-tenants.md)

## Defaults

| Setting | Default |
|---------|---------|
| Master enabled | **Off** |
| Per-event toggles | On when master is on |
| Daily usage summary | **Off** |
| Daily send time | `08:00` Europe/Madrid |
| Recipients | `PLATFORM_OPERATOR_EMAIL` + optional extra emails |
| SMTP | Platform mail settings (`/platform/feature-digest`) or global `SMTP_*` |

## Activation events (once per tenant)

| Event key | Trigger |
|-----------|---------|
| `first_menu_item` | First `Product` created for the tenant |
| `first_table` | First `Table` created |
| `first_qr_menu` | First time `public_slug` is assigned |
| `first_order` | First guest/table order created |
| `first_staff` | First non-owner staff user created |
| `three_login_days` | Successful staff logins on at least 3 distinct calendar days (Europe/Madrid) |

Markers live in `platform_tenant_activation_event` (unique on `tenant_id` + `event_key`). A background worker sends pending mails and stamps `notified_at`. If SMTP fails for every recipient, pending events and the daily summary wait about one hour before the next send attempt.

`three_login_days` counts distinct Europe/Madrid dates from `login_event.logged_in_at` for that tenant. Failed logins are not stored and do not count. Three logins on the same Madrid day do not qualify. The login path claims the event when the third distinct day is reached; the activation worker also claims tenants that already qualify. First-* emails stay unchanged.

The platform dashboard does not currently label a restaurant "activated"; this KPI is the extra milestone mail and settings checkbox, not a replacement for the first-* events.

### Activation email body (outreach)

Each milestone mail includes **tenant contact and usage** so operators can write the restaurant directly:

- Owner account email (and name when set); restaurant profile email/phone when different
- Registration timestamp (`Tenant.created_at`, Europe/Madrid)
- Menu item count, total staff login count, staff user count
- Public menu slug when present

Daily usage summary stays aggregate (no owner email dump).

## Operator UI / API

- UI: `/platform/settings` (Activation and usage notifications)
- `GET`/`PUT` `/platform/activation-notifications/settings` (platform JWT)

## Ops notes

- Quiet by default; enable only when you want the mailbox to receive milestones.
- Do not use `@example.com` as a live recipient.
- Worker skips when the DB pool is under pressure and does not hold sessions across SMTP awaits.
