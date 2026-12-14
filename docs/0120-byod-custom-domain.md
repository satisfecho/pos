# BYOD: bring your own domain (#570 / #574)

Restaurants can attach a **custom hostname** so guests open that host and land on the restaurant **public menu**, instead of only `satisfecho.de` path URLs (`/public-menu/{slug}`).

**Default:** unset. Platform host + `public_slug` behaviour is unchanged.

## Owner flow (Settings)

1. **Settings → Business profile → Custom domain (BYOD)**
2. Enter a hostname only (e.g. `menu.yourrestaurant.com`). URLs like `https://menu.yourrestaurant.com/` are normalized to the hostname.
3. Save. Empty clears the domain and releases the unique claim.
4. **Verify ownership** before Host routing is active (#574):
   - **DNS TXT:** create a TXT record named `_satisfecho-domain.<your-hostname>` whose value is the challenge token shown in Settings (or `satisfecho-domain-verification=<token>`).
   - **HTTP (optional extra):** serve `/.well-known/satisfecho-domain-verification` on that hostname with the challenge token as the body (plain text). When DNS already points at Satisfecho, the edge serves this path from the API. The verify API only fetches that path after DNS resolve, and only if every address is a public unicast IP (no loopback, RFC1918, link-local, unique-local, or metadata-style ranges). Redirects are not followed. Prefer TLS; HTTP is fallback. DNS TXT remains the primary proof.
5. Click **Verify ownership**. On success the domain becomes **verified** and `GET /public/resolve-host` can map Host to your tenant.
6. Point DNS at the Satisfecho edge (if not already), then arrange TLS.

Until verified, saving a hostname only holds a **pending** claim (uniqueness). Guests are **not** routed to that tenant.

### Public layout templates (#595)

In the same Settings block, owners pick **Public layout on your domain**:

| Template | Guest `/` on a **verified** custom Host |
|----------|-----------------------------------------|
| **Menu first** (default) | Public menu (`/public-menu/{slug}`), same as before #595 |
| **Simple storefront** | Storefront home (`/site/{slug}`) with a short nav: Home, Menu, and optional About / Book / Waitlist |

About reuses the restaurant **description**. Book and waitlist reuse existing public routes. Pending / unverified hosts still 404 on `resolve-host`. Platform `satisfecho.de` `/` stays the marketing landing. This is not a CMS.

This field is **not** the same as **Website** (a clickable external marketing link).

## Guest behaviour

| Host | Path `/` | Other paths |
|------|----------|-------------|
| Platform (`satisfecho.de`, localhost, shared dev) | Marketing landing (unchanged) | Path-based public routes |
| **Verified** custom domain (layout **menu first**, default) | App resolves Host and navigates to `/public-menu/{slug}` | Same SPA: `/public-menu/…`, `/{slug}/book`, etc. still work |
| **Verified** custom domain (layout **storefront**) | App navigates to `/site/{slug}` (simple home + nav) | Nav can include About (`/site/{slug}/about`), Book, Waitlist; menu stays `/public-menu/{slug}` |
| Pending / unverified custom domain | No tenant resolve (404 from resolve-host) | N/A |

Backend: `GET /public/resolve-host` (optional `?host=` for tests; otherwise `X-Forwarded-Host` / `Host`). Soft-deleted tenants, pending claims, and platform hosts return 404.

HTTP challenge: `GET /.well-known/satisfecho-domain-verification` (HAProxy/nginx → API). Optional `?host=` for tests.

## DNS

Typical options (ops choose per customer):

- **CNAME** `menu.customer.com` → the Satisfecho production hostname (or a stable alias you document for amvara9).
- **A / AAAA** apex or name → the Satisfecho edge IP(s).

Ownership TXT (preferred verify path; HTTP well-known is a constrained extra):

- Name: `_satisfecho-domain.menu.customer.com`
- Value: challenge token from Settings

Until ownership is verified, Host resolve will not map guests to the tenant even if DNS already points at the edge.

## TLS (ACME for verified domains, #594)

HAProxy production loads **all** PEMs from `certbot/haproxy-certs/` (SNI). **Automated ACME** issues and renews certificates **only** for ownership-**verified** custom hostnames. Pending / unverified claims stay fail-closed (no certbot, no PEM).

### Automated (preferred on amvara9)

1. Restaurant completes **Verify ownership** (DNS TXT or HTTP well-known). Guests still need DNS pointed at the edge.
2. On the production host, enable edge ACME (never put Let's Encrypt **account private keys** in `config.env` or git):

```bash
# config.env (or export) - contact matches SECURITY.md report mailbox by default
ACME_ENABLED=1
# ACME_EMAIL=ralf.roeber@amvara.de
# ACME_DIRECTORY=production   # or staging for LE staging
```

3. Issue or refresh PEMs for every verified hostname (or one host):

```bash
cd /development/pos
./scripts/issue-byod-acme-certs.sh --dry-run          # list only
ACME_ENABLED=1 ./scripts/issue-byod-acme-certs.sh     # all verified
ACME_ENABLED=1 ./scripts/issue-byod-acme-certs.sh menu.customer.com
```

The script loads verified names via `python -m app.list_verified_custom_domains`, runs `certbot certonly --webroot` with lineage `byod-<hostname>`, combines fullchain+privkey into `certbot/haproxy-certs/<hostname>.pem`, then `docker exec pos-haproxy kill -HUP 1`. Reuses the existing Let's Encrypt account on the host (same as `satisfecho.de`).

4. Optional renew hook (combine + HUP when certbot renews a `byod-*` lineage):

```bash
sudo ln -sf /development/pos/scripts/renew-byod-acme-hook.sh \
  /etc/letsencrypt/renewal-hooks/deploy/pos-byod-acme.sh
```

Host cron example (UTC): see `docs/0001-ci-cd-amvara9.md` and `certbot/README.md`.

### Manual PEM (fallback)

1. Obtain a certificate for that hostname (certbot webroot or another CA).
2. Combine fullchain + privkey into one PEM named for the host (see `docs/0026-haproxy-ssl-amvara9.md` and `certbot/README.md`).
3. Place it under `certbot/haproxy-certs/` on the production host (gitignored; never commit keys).
4. Reload HAProxy (`kill -HUP 1` inside the haproxy container, or your usual reload).

ACME HTTP-01 for new names still uses `/.well-known/acme-challenge` on port 80 (prod cfg excludes that path from HTTPS redirect; front nginx serves `certbot/www`).

## HAProxy / maps

Custom domains that resolve to the same edge as `satisfecho.de` already hit the same front/API backends (path routing only; no per-tenant Host ACL required for MVP).

`/.well-known/satisfecho-domain-verification` is routed to the API (see `haproxy*.cfg` and `front/nginx.conf`).

Optional ops helper (not required for app routing):

```bash
# From repo root, with DB reachable (e.g. docker compose exec back …):
docker compose exec back python -m app.export_custom_domains_map
```

Writes `hostname public_menu_path` lines for **verified** domains only. App-layer resolve remains the source of truth for MVP.

Do **not** hard-code restaurant hostnames in `haproxy.prod.cfg`.

## Data model

- Columns: `tenant.custom_domain` (nullable `VARCHAR(253)`), partial unique index; `custom_domain_challenge`; `custom_domain_verified_at`; `public_layout_template` (`menu_first` default or `storefront`); `storefront_nav_about` / `storefront_nav_book` / `storefront_nav_waitlist` (boolean, default true)
- Migrations: `back/migrations/20261212123000_tenant_custom_domain.sql`, `back/migrations/20261213011500_tenant_custom_domain_ownership.sql`, `back/migrations/20261213222000_tenant_public_layout_template.sql`
- Helpers: `back/app/tenant_custom_domain.py` (normalize, reserved hosts, challenge, resolve, HTTP destination checks); `back/app/public_layout.py` (layout template, storefront nav, `root_path`)
- Settings: `PUT /tenant/settings` with `custom_domain` (clear with `""`); `public_layout_template` / storefront nav flags; `POST /tenant/settings/custom-domain/verify`
- HTTP verify (#581): resolve first, refuse non-public destinations, pin the TCP connection to a resolved public IP, path `/.well-known/satisfecho-domain-verification` only, HTTPS TLS 1.2+ only, no redirects, do not log challenge bodies. Tests: `back/tests/test_tenant_custom_domain.py` (`TenantCustomDomainHttpSsrfTests`)
- Soft-delete (inactive housekeeping) **clears** custom domain fields so the unique index cannot squat for the retention window

Reserved / rejected: `satisfecho.de`, localhost, `*.sslip.io`, IPs, non-FQDN labels, collisions, soft-deleted / unverified tenants on resolve.

## Out of scope (this slice)

- Buying domains for customers
- Committing live certs or private keys
- Changing production DNS without ops
- Issuing certificates for **unverified** or pending hostnames

## Related docs

- Public branding / slug: `docs/0028-tenant-public-branding.md`
- HAProxy SSL: `docs/0026-haproxy-ssl-amvara9.md`
- Certbot layout + BYOD ACME: `certbot/README.md`
- Public SEO (marketing stays on `satisfecho.de`): `docs/0055-public-seo.md`
