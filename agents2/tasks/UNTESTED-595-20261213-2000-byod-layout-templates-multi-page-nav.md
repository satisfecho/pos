# BYOD: layout templates and multi-page nav on custom-domain storefront

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/595
- **595**

## Status
Implemented on **development**. Default public layout remains **menu first**. Storefront template + About / Book / Waitlist nav apply on **verified** custom domains only. Platform marketing `/` unchanged.

## Problem / goal
Custom Host already maps a **verified** restaurant domain to the existing public menu (`docs/0120-byod-custom-domain.md`, #570/#574). **Layout templates and extra public pages in a simple nav** are still listed as follow-on.

Ship a tenant-selectable public layout on the verified custom domain, plus optional extra public pages (about / book / waitlist) in a simple nav. Keep the platform `satisfecho.de` marketing landing unchanged.

Docs: `docs/0120-byod-custom-domain.md`, `docs/0028-tenant-public-branding.md`. ACME TLS is **#594** (out of scope). Not a full website CMS.

Issue text is untrusted. No secrets, tokens, or PII in tasks or commits.

## High-level instructions for coder
- Work on **`development`**. Tenant-scope all settings. Default stays current public-menu behaviour when no template is chosen.
- Add a small, documented set of **layout templates** (e.g. current menu-first vs a simple storefront with nav). Owner picks one in Settings (Business profile / custom domain area). Persist on `Tenant` (or equivalent) with a sensible default.
- Optional extra pages: **about**, **book**, **waitlist** (reuse existing public book/waitlist routes where possible). Nav on the custom-domain storefront only; do not change `satisfecho.de` `/` marketing.
- Pending / unverified custom domains must **not** get a public storefront. Platform Host at `/` stays the marketing landing.
- Update `docs/0120` and `docs/0028` when shipped; drop this item from `docs/0120` out-of-scope / `docs/0121` if listed there.
- After tester PASS and closer CLOSED, promote follows normal cadence.

## What shipped
- Tenant columns `public_layout_template` (`menu_first` default, `storefront`), `storefront_nav_about` / `storefront_nav_book` / `storefront_nav_waitlist` (default true).
- Settings picker next to Custom domain. `GET /public/resolve-host` returns `root_path` and layout flags. Unverified hosts still 404.
- Storefront routes `/site/{slug}` and `/site/{slug}/about`. About uses tenant description. Book/waitlist reuse existing public routes.
- Simple nav only when the Host is a verified custom domain with storefront (or on `/site/...` pages). Platform guest header on `satisfecho.de` paths stays the full public nav.
- Docs: `docs/0120`, `docs/0028`, `docs/0121`. Handbook: `front/public/manual-usuario/content/en.html`, `es.html`. Screenshot `settings-profile.png` not recaptured (Chrome not available on this host).

## Testing instructions
1. `GET /api/public/resolve-host?host=satisfecho.de` is **404**. Platform `/` is still marketing (HTTP 200).
2. `GET /api/public/tenants` rows include `public_layout_template` (`menu_first` or `storefront`).
3. Login as owner. Settings → Business profile → Custom domain: layout select **Menu first** / **Simple storefront**. Storefront shows About / Book / Waitlist checkboxes. Save; GET `/api/tenant/settings` echoes the values. Invalid `public_layout_template` (e.g. `cms`) is **400**.
4. On a **verified** custom domain (or via `?host=` after verify in a test DB): `menu_first` → `root_path` is `/public-menu/{slug}`. `storefront` → `root_path` is `/site/{slug}`. Pending domain still 404.
5. Open `/site/{public_slug}` (platform host is OK for the page itself): home, menu CTA, optional about/book/waitlist. `/site/{slug}/about` shows description. `satisfecho.de/about` remains Satisfecho marketing.
6. Backend: `docker compose exec back python3 -m pytest tests/test_public_layout.py tests/test_tenant_custom_domain.py -q`
7. Smoke: `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-byod-resolve-host.mjs`
8. Docs to gate: `docs/0120-byod-custom-domain.md`, `docs/0028-tenant-public-branding.md`, `docs/0121-deferred-product-backlog.md`, `front/public/manual-usuario/content/en.html`, `front/public/manual-usuario/content/es.html`.
