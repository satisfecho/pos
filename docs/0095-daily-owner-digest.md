# Daily owner digest email (#464)

Per-tenant **operational** morning email for restaurant owners: yesterday's paid sales, channel mix, optional unpaid / deferred-card tickets, and optional low-stock product alerts.

This is **not** the platform monthly feature digest ([0093-platform-feature-digest.md](0093-platform-feature-digest.md)).

## Behaviour

| Item | Default |
|------|---------|
| Enabled | **Off** (`daily_owner_digest_enabled`) |
| Send time | `07:00` local (`daily_owner_digest_send_time`) |
| Timezone | Tenant `timezone`, else **Europe/Madrid** |
| Recipients | Verified **owner** and **admin** users + optional `daily_owner_digest_extra_emails` |
| Unpaid section | On when digest on (`daily_owner_digest_include_unpaid`) |
| Low stock | On when digest on (`daily_owner_digest_include_low_stock`) |
| Idempotency | One send per tenant per local calendar day (`daily_owner_digest_last_sent_on`) |
| SMTP | Tenant SMTP if set, else global; **skip** (no stamp) when credentials missing |

Sales totals reuse the same revenue rules as Reports (`paid` / `completed`, exclude cancelled items). Channel mix: dine-in vs take-away table names vs delivery (`satisfecho_delivery` / `marketplace`).

## Settings UI

**Settings → Email (SMTP)** → **Daily owner digest**. Requires SMTP for mail to leave the server.

## Worker

`owner_digest_worker` runs every ~5 minutes inside the FastAPI process (same style as reservation reminder heartbeat). Never blocks POS request paths.

## Ops notes

- Do not use `@example.com` as a digest recipient in tests or real sends.
- Do not log full recipient lists with PII beyond normal mail success/failure lines.
- Soft-deleted tenants are skipped.
