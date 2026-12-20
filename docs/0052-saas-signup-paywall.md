# SaaS signup paywall (platform monetization)

Hard paywall for **restaurant / tenant** signups (GitHub issue #296). After guided signup priming (`/register` / `/signup`), new tenants must start a **free trial** or **paid subscription** before using the staff app. This is **platform billing of Satisfecho**, not tenant Stripe keys for guest order payments.

## Defaults

| Setting | Default | Notes |
|---------|---------|--------|
| `SAAS_PAYWALL_ENABLED` | `false` | Off for local/demo so existing workflows keep working. Enable in production when ready. Pass into the `back` container via `docker compose --env-file config.env` (compose maps `SAAS_*`); Puppeteer smoke: `npm run test:paywall --prefix front` (see `docs/testing.md`). |
| `SAAS_TRIAL_DAYS` | `14` | Length of free trial. |
| `SAAS_PLAN_PRICE_CENTS` | `4900` | Display price (€49 / month). |
| `SAAS_PLAN_CURRENCY` | `eur` | Display + Stripe currency. |
| `SAAS_STRIPE_PRICE_ID` | empty | Optional Stripe Price ID. When set **and** `STRIPE_SECRET_KEY` is set, Checkout is offered. Without it, **Start free trial** still works (no card). |
| `SAAS_STRIPE_WEBHOOK_SECRET` | empty | Stripe webhook signing secret (`whsec_…`) for `POST /saas/webhook`. Required to sync cancel / `past_due` / renewals without the browser. |
| `STRIPE_SECRET_KEY` / `STRIPE_PUBLISHABLE_KEY` | empty | Platform keys for SaaS Checkout (same env vars as order fallback). |

## Tenant state

Columns on `tenant`:

- `saas_subscription_status`: `none` \| `trialing` \| `active` \| `canceled` \| `past_due` \| `grandfathered`
- `saas_trial_ends_at`, `saas_subscription_ends_at`
- `saas_stripe_customer_id`, `saas_stripe_subscription_id`

**Existing tenants** are set to `grandfathered` by migration (full access forever under this MVP).

**New tenants** when paywall is enabled get `none` at `POST /register`. When paywall is disabled, new tenants are `grandfathered`.

## Enforcement

- **Frontend:** `authGuard` redirects staff users without access to `/paywall`. Login and signup finish CTA do the same. HTTP **402** from APIs also navigates to `/paywall`.
- **Backend:** When `SAAS_PAYWALL_ENABLED=true`, middleware returns **402** `saas_subscription_required` for authenticated tenant staff on non-exempt paths. Exempt: auth, `/saas/*`, `/onboarding/*`, `/products/*` (signup priming), `/users/me*`, public guest routes, provider/platform/courier.

## API

- `GET /saas/config` - public plan flags (`enabled`, `trial_days`, `price_cents`, `currency`, `stripe_checkout_available`) plus a forward-compatible **`plans`** array (currently one `hosted_standard` tier with the same price/trial). Used by `/paywall`, signup, and the public **`/pricing`** page (#328).
- `GET /saas/subscription` - current tenant status (auth)
- `POST /saas/start-trial` - owner/admin; starts trial
- `POST /saas/checkout-session` - Stripe Checkout URL when configured
- `POST /saas/confirm-checkout` - after redirect with `session_id` (fast path)
- `POST /saas/webhook` - Stripe billing webhook (signature via `SAAS_STRIPE_WEBHOOK_SECRET`); source of truth for subscription lifecycle

## Public pricing page

Prospects can open **`/pricing`** (linked from landing / features nav and footer) to see:

- **QR Menu free forever** - a dedicated zero-cost tier (and hero callout) before paid options; aligned with README **Start with one feature**.
- Hosted monthly price and trial days from live `GET /saas/config` (env-driven; no drifting hardcoded copy).
- A short “what’s included” list on the hosted tier (QR ordering, kitchen/bar, reservations, reports, loyalty).
- Self-host / AGPLv3 as a zero license-cost alternative.
- Optional **professional support** at **€50/h + tax** with contact CTA (`hello@satisfecho.de`).
- When `SAAS_PAYWALL_ENABLED` is false, the page still shows plan numbers but states that hosted paywall billing is **not** required on that deployment.

Smoke: `npm run test:pricing --prefix front` (see `docs/testing.md`).

## Stripe webhook

Point a Stripe Dashboard webhook (or CLI forward) at **`{API}/saas/webhook`** (include the app root path if mounted under `/api`).

**Events to enable:**

- `checkout.session.completed`
- `customer.subscription.updated`
- `customer.subscription.deleted`
- `customer.subscription.created` (optional; same apply path as updated)

Signing secret → `SAAS_STRIPE_WEBHOOK_SECRET`. Checkout and Subscription metadata include `tenant_id` so events resolve the restaurant even before `confirm-checkout` runs. `confirm-checkout` remains a fast path after redirect; cancel / `past_due` / renewals sync via the webhook alone.

## Flow

1. Register + guided onboarding (products / photos).
2. Finish → `/paywall` (when enabled).
3. Start trial (or Stripe Checkout) → staff dashboard unlocks.
4. Stripe lifecycle (renew / past_due / cancel) updates tenant columns via webhook.

## Guided restaurant signup wizard

Public multi-step UX at **`/register`** (alias **`/signup`**) that primes a new restaurant before the hard paywall or staff dashboard. Distinct from **provider** signup (`/provider/register`) and from **platform operator** oversight ([0059-platform-operator-portal.md](0059-platform-operator-portal.md)).

### Guest path

1. Landing (or `/features`) → **Create account** → `/register` (or `/signup`; same component).
2. Wizard steps (client-side `step` 0-5):
   | Step | UI | What happens |
   |------|-----|----------------|
   | 0 | Intro + "Get started" | No API calls. |
   | 1 | Restaurant + owner account | `POST /register` requires a valid owner email, creates tenant + owner user with `email_verified=false`, and emails a six-digit code (#442). Reserved example / special-use domains are rejected (`email_domain_not_allowed`, #567; see [0088](0088-owner-signup-email-verify-inactive-tenants.md)). Restaurant profile email is not collected here. Invalid phone is rejected before any tenant row is written (#655). Tenant `saas_subscription_status` is `none` when paywall is on, else `grandfathered`. Optional address / phone / maps URL stored on the tenant. Staff login is blocked until verify. |
   | 2 | Email verification | Owner enters the code; `POST /register/verify-email` then login. Platform operator (`PLATFORM_OPERATOR_EMAIL`) is notified on success. |
   | 3 | Starter products | `POST /onboarding/starter-products` seeds default beverages (Coffee, Coca Cola, Water) for the new tenant. |
   | 4 | Photos / price tweak | Authenticated `PATCH`/`upload` on `/products/*` for those starter rows (optional images). |
   | 5 | Done (QR + public menu link) | Finish CTA: **`/paywall`** when `SAAS_PAYWALL_ENABLED=true`, else **`/dashboard`**. |
3. When paywall is on: trial or Stripe Checkout on `/paywall` unlocks the staff app (see **Flow** and **API** above).
4. Platform operators can later review the new tenant under `/platform` (signups metric, tenant detail) - see [0059-platform-operator-portal.md](0059-platform-operator-portal.md).

### Priming vs 402 middleware

While status is still `none`, signup priming must not hit the hard paywall. Exempt prefixes are listed under **Enforcement** (and in `SAAS_EXEMPT_PREFIXES` in `back/app/saas_billing.py`). For the wizard specifically:

| Path prefix | Role in signup |
|-------------|----------------|
| `/register` | Create tenant + owner |
| `/token` (and refresh/logout) | Login after register |
| `/onboarding` | Seed starter products |
| `/products` | Price updates and image upload during priming |
| `/users/me` | Session / “who am I” while finishing |
| `/saas` | Config, trial, checkout after finish |

Staff routes outside that set return **402** `saas_subscription_required` until trial/subscribe (or grandfathering when the flag is off).

### Smokes

- Wizard UI only (no tenant create): `npm run test:guided-signup-wizard --prefix front` - see `docs/testing.md`.
- Full paywall path (creates a tenant): `npm run test:paywall --prefix front` when the flag is on.

## Production enablement

Keep **`SAAS_PAYWALL_ENABLED=false`** until this checklist is done. Do **not** flip the flag mid-deploy without webhook + Price ID ready - cancel / `past_due` / renewals will not sync. amvara9 ops pointer: [0001-ci-cd-amvara9.md](0001-ci-cd-amvara9.md) (§ SaaS paywall).

Ordered checklist (local or amvara9 `/development/pos`):

1. **Stripe Price + platform keys** - Create a recurring Price in Stripe Dashboard (or API). Set in `config.env`:
   - `STRIPE_SECRET_KEY` / `STRIPE_PUBLISHABLE_KEY` (platform SaaS Checkout)
   - `SAAS_STRIPE_PRICE_ID=price_…`
   - Optional display overrides: `SAAS_TRIAL_DAYS`, `SAAS_PLAN_PRICE_CENTS`, `SAAS_PLAN_CURRENCY`
2. **Dashboard webhook** - Developers → Webhooks → endpoint **`https://<host>/api/saas/webhook`** (prod behind HAProxy; local: Stripe CLI forward to `{API}/saas/webhook`). Enable events listed under **Stripe webhook** above. Copy signing secret → `SAAS_STRIPE_WEBHOOK_SECRET=whsec_…`.
3. **Confirm grandfathering** - Existing restaurants must stay `grandfathered` (migration already did this). Spot-check before enabling:
   ```bash
   docker compose --env-file config.env exec -T back \
     python -c "from sqlmodel import Session, select; from app.db import engine; from app import models; s=Session(engine); rows=s.exec(select(models.Tenant.id, models.Tenant.name, models.Tenant.saas_subscription_status)).all(); print('\n'.join(f'{i}\t{n}\t{st}' for i,n,st in rows))"
   ```
4. **Enable flag** - Set `SAAS_PAYWALL_ENABLED=true` in `config.env`, then recreate **back** so compose injects env:
   ```bash
   # Local
   docker compose --env-file config.env -f docker-compose.yml -f docker-compose.dev.yml up -d back
   # amvara9
   cd /development/pos && docker compose --env-file config.env -f docker-compose.yml -f docker-compose.prod.yml up -d back
   ```
5. **Verify config** - Expect `"enabled": true`:
   ```bash
   # Local (HAProxy)
   curl -sS http://127.0.0.1:4202/api/saas/config
   # Production
   curl -sS https://www.satisfecho.de/api/saas/config
   ```
6. **Dry-run signup** - Register a throwaway restaurant → finish onboarding → land on `/paywall` → **Start free trial** (or Checkout) → staff dashboard unlocks. Existing grandfathered tenants must still reach `/dashboard` without `/paywall`.
7. **Smoke (optional)** - With paywall on:
   ```bash
   BASE_URL=http://127.0.0.1:4202 REQUIRE_PAYWALL=1 npm run test:paywall --prefix front
   # Prod example:
   BASE_URL=https://www.satisfecho.de REQUIRE_PAYWALL=1 npm run test:paywall --prefix front
   ```
   Full notes: `docs/testing.md` (§ SaaS signup paywall). Restore `SAAS_PAYWALL_ENABLED=false` afterward if this was only a local dry-run.

**Rollback:** set `SAAS_PAYWALL_ENABLED=false`, recreate `back`. Middleware and `/paywall` redirects stop; tenants already `trialing`/`active` keep their columns.
