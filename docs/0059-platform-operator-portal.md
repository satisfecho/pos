# Platform operator portal - Documentation

This document describes the **platform operator portal**: login and SaaS oversight for Satisfecho platform administrators. It is distinct from the **provider portal** (`/provider`) and **tenant staff** login (`/login`).

---

## 1. Overview

Platform operators can:

- **Log in** at `/platform/login` (scope `platform` on `/token`).
- View a **dashboard** at `/platform` with:
  - Total tenant (client) count
  - New tenant sign-ups in the last 30 days
  - Login activity (total count, last login time, last 24 hours / 7 days)
  - **Usage over time** chart: **7 / 30 / 90** days (daily buckets) plus **1 year / 3 years** (monthly buckets). The first and last axis dates stay fully inside the chart (the last tick is end-anchored so it is not clipped at the SVG edge).
  - **Top 10 most active clients** for the selected period (staff logins by `login_event.tenant_id`)
  - **All tenants** AG Grid: sort, column filters, quick filter, pagination (default **500** rows/page), client logins desc by default. The empty search placeholder (**Search by name, owner, or email**, and the other locale strings) stays fully readable in the field. Each **Client logins** cell stacks the login count above the muted last-login date (#657). Name / owner / actions use Angular navigation (or mailto / new-tab menu) so AG Grid cell focus does not swallow clicks (#619). **Menu** and **Details** stay visually separate in the Actions column. Restaurant **display names are not unique**; use **Id**, **Created**, and **Owner** to tell two rows with the same name apart (#699).
  - Recent login events (who logged in, which tenant, scope)
- Open a **tenant detail** page at `/platform/tenants/{id}` with:
  - Owner and business contact (email, phone). **Owner (contact)** is the signup mailbox. **Business email** is the optional restaurant profile field (`Tenant.email`) and is often empty because register does not collect it.
  - Activity stats (products, tables, users, orders, reservations)
  - **Staff accounts** (email + role + **login count / last login**) - whom to contact
  - Links to **public pages** for that tenant:
    - `/public-menu/{id}` - guest menu
    - `/{slug}/book` or `/book/{id}` - reservations / booking
    - `/waitlist/{id}` - waitlist
    - `/delivery/{id}` - Satisfecho Delivery checkout

Operator users live in the same `User` table with `role=platform_operator`, `tenant_id=NULL`, and `provider_id=NULL`.

![All tenants grid with stacked Client logins](screenshots/platform-tenants-grid.png)

---

## 2. URLs

| Purpose | URL |
|--------|-----|
| Operator login | `/platform/login` |
| Operator dashboard | `/platform` |
| Platform settings (support WhatsApp + activation emails) | `/platform/settings` |
| Monthly feature digest | `/platform/feature-digest` |
| Signup congratulations mail | `/platform/signup-congrats` |
| Tenant detail | `/platform/tenants/{tenantId}` |
| Guest menu (review) | `/public-menu/{tenantId}` |
| Guest booking | `/{public_slug}/book` (preferred) or `/book/{tenantId}` |
| Guest waitlist | `/waitlist/{tenantId}` |
| Guest delivery checkout | `/delivery/{tenantId}` |

---

## 3. Backend API

All endpoints require a JWT from login with `?scope=platform`.

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/token?scope=platform` | Operator login (email + password). |
| `GET` | `/platform/me` | Current operator profile. |
| `GET`/`PUT` | `/platform/support-contacts` | Named WhatsApp support contacts (e.g. Yoel, Ralf) for staff Need help?. |
| `GET` | `/public/platform-support-contacts` | Enabled support contacts (public; dashboard buttons). |
| `GET` | `/platform/metrics` | Aggregated metrics + recent tenants/logins + `usage_series` + `top_active_tenants` (`usage_days`: 7, 30, 90, 365, 1095). |
| `GET` | `/platform/usage` | Usage series + top-active tenants (`days`: 7, 30, 90, 365, 1095). Year windows return monthly buckets. |
| `GET` | `/platform/tenants` | Up to 5000 tenants with `tenant_login_count` / `tenant_last_login_at`. |
| `GET` | `/platform/tenants` | All tenants (up to 100) with owner contact, owner login count/last login, and counts. |
| `GET` | `/platform/tenants/{id}` | Tenant detail + staff contacts (each with login count / last login). |
| `GET`/`PUT` | `/platform/feature-digest/settings` | Platform SMTP + digest locale (default `en`). |
| `GET` | `/platform/feature-digest/audience` | Count of subscribed verified owners. |
| `GET`/`POST` | `/platform/feature-digest/campaigns` | List / queue a monthly feature digest send. |
| `GET`/`PUT` | `/platform/activation-notifications/settings` | Opt-in activation + daily usage email toggles (#600). |
| `GET`/`PUT` | `/platform/signup-congrats/settings` | Signup congratulations toggles, delay, CC (#658). |
| `GET`/`PUT` | `/platform/signup-congrats/templates` | Per-language congratulations subject/body (#658). |

Successful logins (all scopes) append a row to `login_event` for operator metrics.

Monthly feature digest details: [0093-platform-feature-digest.md](0093-platform-feature-digest.md).
Activation notifications: [0123-platform-activation-notifications.md](0123-platform-activation-notifications.md). Milestones include first menu item, table, public slug, order, staff invite, and staff logins on 3 distinct Europe/Madrid days.
Signup congratulations mail: [0133-signup-congratulations-email.md](0133-signup-congratulations-email.md).

---

## 4. Creating the first operator

Set credentials in **`config.env`** (never commit real passwords):

```env
PLATFORM_OPERATOR_EMAIL=ops@yourcompany.de
PLATFORM_OPERATOR_PASSWORD=CHANGE_THIS_secure_password
```

Then run (with backend in Docker):

```bash
docker compose exec back python -m app.seeds.ensure_platform_operator
```

The seed is idempotent: re-running updates the password and ensures role/tenant fields are correct.

**Important:** Login checks the **database hash**, not `config.env` by itself. If you change `PLATFORM_OPERATOR_PASSWORD` in `config.env` on the host, run the seed again (and pass the password into the container if it is not already in the process env), e.g. on amvara9:

```bash
cd /development/pos
# inject from config.env - do not paste the password into shell history if you can avoid it
set -a && source <(grep -E '^PLATFORM_OPERATOR_(EMAIL|PASSWORD)=' config.env | sed 's/^/export /') && set +a
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T \
  -e PLATFORM_OPERATOR_EMAIL \
  -e PLATFORM_OPERATOR_PASSWORD \
  back python -m app.seeds.ensure_platform_operator
```

Failed logins are rate-limited (**5 per 15 minutes** per client IP). After several wrong attempts you get **429**; wait or try from another network after the hash is synced.

---

## 5. Security notes

- Operator endpoints expose **tenant owner/staff emails** and business contact fields to **platform operators only** - not to other tenants or public users.
- Customer/guest PII (reservation guest emails, order customer data) is not shown on the platform dashboard.
- Use a dedicated operator account; do not reuse tenant staff or provider credentials.
- Protect `PLATFORM_OPERATOR_PASSWORD` like any admin secret (deployment env / secrets manager).
