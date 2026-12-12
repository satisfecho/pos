# BYOD: bring your own domain (#570)

Restaurants can attach a **custom hostname** so guests open that host and land on the restaurant **public menu**, instead of only `satisfecho.de` path URLs (`/public-menu/{slug}`).

**Default:** unset. Platform host + `public_slug` behaviour is unchanged.

## Owner flow (Settings)

1. **Settings → Business profile → Custom domain (BYOD)**
2. Enter a hostname only (e.g. `menu.yourrestaurant.com`). URLs like `https://menu.yourrestaurant.com/` are normalized to the hostname.
3. Save. Empty clears the domain.
4. Point DNS at the Satisfecho edge (see below), then arrange TLS.

This field is **not** the same as **Website** (a clickable external marketing link).

## Guest behaviour

| Host | Path `/` | Other paths |
|------|----------|-------------|
| Platform (`satisfecho.de`, localhost, shared dev) | Marketing landing (unchanged) | Path-based public routes |
| Configured custom domain | App resolves Host and navigates to `/public-menu/{slug}` | Same SPA: `/public-menu/…`, `/{slug}/book`, etc. still work |

Backend: `GET /public/resolve-host` (optional `?host=` for tests; otherwise `X-Forwarded-Host` / `Host`). Soft-deleted tenants and platform hosts return 404.

## DNS

Typical options (ops choose per customer):

- **CNAME** `menu.customer.com` → the Satisfecho production hostname (or a stable alias you document for amvara9).
- **A / AAAA** apex or name → the Satisfecho edge IP(s).

Until DNS points at the edge, Host resolve will not see live traffic for that name.

## TLS (manual PEM first)

HAProxy production already loads **all** PEMs from `certbot/haproxy-certs/` (SNI). Automated ACME for arbitrary customer domains is a follow-on ops unlock.

For each custom domain:

1. Obtain a certificate for that hostname (certbot webroot or another CA).
2. Combine fullchain + privkey into one PEM named for the host (see `docs/0026-haproxy-ssl-amvara9.md` and `certbot/README.md`).
3. Place it under `certbot/haproxy-certs/` on the production host (gitignored; never commit keys).
4. Reload HAProxy (`kill -HUP 1` inside the haproxy container, or your usual reload).

ACME HTTP-01 for new names still uses `/.well-known/acme-challenge` on port 80 (prod cfg excludes that path from HTTPS redirect).

## HAProxy / maps

Custom domains that resolve to the same edge as `satisfecho.de` already hit the same front/API backends (path routing only; no per-tenant Host ACL required for MVP).

Optional ops helper (not required for app routing):

```bash
# From repo root, with DB reachable (e.g. docker compose exec back …):
docker compose exec back python -m app.export_custom_domains_map
```

Writes `hostname public_menu_path` lines suitable for an HAProxy map (edge rewrite later). App-layer resolve remains the source of truth for MVP.

Do **not** hard-code restaurant hostnames in `haproxy.prod.cfg`.

## Data model

- Column: `tenant.custom_domain` (nullable `VARCHAR(253)`), partial unique index.
- Migration: `back/migrations/20261212123000_tenant_custom_domain.sql`
- Helpers: `back/app/tenant_custom_domain.py` (normalize, reserved hosts, resolve)
- Settings: `PUT /tenant/settings` with `custom_domain` (clear with `""`)

Reserved / rejected: `satisfecho.de`, localhost, `*.sslip.io`, IPs, non-FQDN labels, collisions, soft-deleted tenants on resolve.

## Out of scope (this slice)

- Buying domains for customers
- Committing live certs or private keys
- Changing production DNS without ops
- Automated ACME for every customer name
- Layout templates / multi-page personalized nav on the custom-domain storefront (follow-on)

## Related docs

- Public branding / slug: `docs/0028-tenant-public-branding.md`
- HAProxy SSL: `docs/0026-haproxy-ssl-amvara9.md`
- Public SEO (marketing stays on `satisfecho.de`): `docs/0055-public-seo.md`
