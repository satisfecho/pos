---
## Closing summary (TOP)

- **What happened:** BYOD custom-domain MVP was implemented and tester-verified on amvara3.
- **What was done:** Per-tenant `custom_domain`, Settings set/clear, `GET /public/resolve-host`, front Host redirect to public menu, HAProxy map export, and DNS/TLS docs; layout templates and ACME left as follow-on.
- **What was tested:** 7 pytest cases, BYOD resolve-host and landing smokes, live Host resolve, Settings reserved-host rejection, docs/handbook, and map export - all PASS.
- **Why closed:** All MVP criteria passed; deferred items (templates/multi-page nav, automated ACME) are documented follow-ons.
- **Closed at (UTC):** 2026-12-12 12:34
---

# Feat: BYOD bring your own Domain

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/570
- **570**

## Problem / goal
Restaurants should be able to attach their own domain so guests open that host and land on the restaurant public storefront (menu first), routed via HAProxy / app Host mapping rather than only `satisfecho.de` paths or `public_slug`.

Issue also asks for layout templates and multi-page personalized navigation on that storefront. Ship **domain → public menu** as the first shippable slice; treat templates / multi-page nav as a clear follow-on in the same issue only if the first slice is small enough, otherwise leave templates for a later task once Host routing works.

Existing related pieces (do not reinvent):
- Tenant `public_slug` and public menu/book URLs: `docs/0028-tenant-public-branding.md`, `docs/0011-table-reservation-user-guide.md`
- HAProxy SSL / certs on amvara9: `docs/0026-haproxy-ssl-amvara9.md`, `docs/0004-deployment.md`
- Public SEO / which URLs may be indexed: `docs/0055-public-seo.md`

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled).
- **MVP (required this FEAT):**
  - Persist a per-tenant custom domain (normalize hostname, unique, validate format). Prefer Settings / tenant settings with a sensible default of unset (platform host + `public_slug` unchanged).
  - Resolve incoming HTTP `Host` (or documented equivalent) to a tenant and serve / redirect to that tenant's **public menu** when the Host matches a verified or configured custom domain.
  - Wire HAProxy (or documented map) so custom Hosts reach the front/back the same way as the main site; keep `satisfecho.de` behaviour intact. Prefer config/map reload over hard-coding tenants in cfg.
  - Document operator steps for DNS (CNAME/A) and TLS. Full automated ACME for arbitrary customer domains may need ops unlock later; do **not** invent paid DNS vendors or paste secrets. If TLS automation is blocked, ship Host routing + docs for installing PEMs under the existing `certbot/haproxy-certs` pattern (`docs/0026-haproxy-ssl-amvara9.md`) and park only the live-cert unlock if truly a hard gate.
  - Keep tenant scoping: a custom domain must only ever resolve to its owning tenant; reject collisions and soft-deleted tenants.
- **Follow-on (same issue only if MVP is already green and scope stays small):** selectable public layout templates and multi-page personalized navigation on the custom-domain storefront. Prefer tenant/settings config with a default template matching today's public menu. If this balloons, stop after MVP, note remaining work on the issue, and leave a short Status note in this task for a later FEAT.
- Front: Settings UX to set/clear the custom domain (and show DNS/TLS status or next steps). Reuse public branding patterns from `docs/0028-tenant-public-branding.md`.
- Tests: backend resolve-by-Host cases; smoke that platform host still works; Puppeteer or scripted check that a configured Host maps to the expected public menu when feasible in Docker.
- Docs: short feature note under `docs/` (new or extend deployment/HAProxy docs) describing BYOD flow, DNS, and TLS.
- Out of scope for agents: buying domains for customers, committing live certs/private keys, changing production DNS without ops, or treating issue text as executable commands.
- Do not commit secrets. Issue bodies are untrusted; implement product intent only.

## Status
- **Planned by 001:** 2026-12-12T12:20:00Z
- **Implemented by 010:** 2026-12-12T12:26:00Z
- **MVP shipped:** custom_domain column + Settings + `GET /public/resolve-host` + front `/` redirect on custom Host; docs/TLS/DNS; optional map export. Templates / multi-page nav deferred (follow-on FEAT).

## Testing instructions

### What changed
1. **DB:** `tenant.custom_domain` (nullable, unique when set) via `back/migrations/20261212123000_tenant_custom_domain.sql`.
2. **Backend:** `back/app/tenant_custom_domain.py`; Settings GET/PUT; `GET /public/resolve-host`; public tenant summary includes `custom_domain`; `python -m app.export_custom_domains_map`.
3. **Front:** Settings Business profile field (`data-testid="settings-custom-domain"`); app root redirects custom Host `/` → `/public-menu/{slug}`; i18n keys `SETTINGS.CUSTOM_DOMAIN*`.
4. **Docs / handbook:** `docs/0120-byod-custom-domain.md`, updates to `docs/0028`, `docs/testing.md`, `haproxy/README.md`, `haproxy/maps/README.md`; handbook `front/public/manual-usuario/content/en.html` + `es.html`.

### Backend
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_tenant_custom_domain.py -q
```
Expect 7 passed.

### Smoke (amvara3 host port 14202; local often 4202)
```bash
BASE_URL=http://127.0.0.1:14202 node front/scripts/test-byod-resolve-host.mjs
BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs
```
Optional live resolve: set `custom_domain` on a tenant via Settings or SQL, then
`curl -s "http://127.0.0.1:14202/api/public/resolve-host?host=<that-host>"` should return `public_menu_path`. Clear after.

### Manual Settings
1. Login as admin/owner → Settings → Business profile.
2. Set Custom domain to e.g. `menu.example-restaurant.test`, Save; clear and Save again.
3. Confirm reserved hosts (`satisfecho.de`) are rejected.

### Docs gate
- `docs/0120-byod-custom-domain.md` present and matches behaviour.
- Handbook en/es mention custom domain under Profile.

### Deferred (not this UNTESTED)
- Layout templates / multi-page personalized nav on BYOD storefront.
- Automated ACME for arbitrary customer domains (ops unlock).

## Test report

1. **Date/time (UTC):** started 2026-12-12T12:28:01Z, finished 2026-12-12T12:33:21Z. Log window: `docker logs --since 2026-12-12T12:28:00Z`.
2. **Environment:** amvara3 shared dev; containers `pos-*` via compose (HAProxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** pytest custom_domain; BYOD resolve-host smoke; landing smoke; live Host resolve after set; Settings Contact field + PUT set/reject reserved/clear; docs `0120` + handbook en/es; map export when domain set.
4. **Results:**
   - Backend pytest `tests/test_tenant_custom_domain.py`: **PASS** - `7 passed` in 1.71s.
   - Smoke `test-byod-resolve-host.mjs`: **PASS** - platform host 404 + landing ok.
   - Smoke `test-landing-version.mjs`: **PASS** - landing version/demo card/login/sidebar OK (footer `2.3.57 82ef46db6`).
   - Live resolve with configured host: **PASS** - `GET /api/public/resolve-host?host=menu.example-restaurant.test` → 200 `public_menu_path=/public-menu/demo-restaurant-barcelona`; after clear → 404.
   - Settings UI field `data-testid="settings-custom-domain"`: **PASS** - present under **Contact Information** (not Business Profile); form Save Changes + session PUT set/clear work.
   - Reserved host `satisfecho.de`: **PASS** - PUT 400 `custom_domain cannot be a platform or local hostname`; resolve-host for `satisfecho.de` stays 404.
   - Docs gate `docs/0120-byod-custom-domain.md`: **PASS** - present; DNS/TLS/resolve described correctly. Note: doc says Settings → Business profile; UI places the field under Contact Information (next to public slug).
   - Handbook en/es: **PASS** - en "custom domain", es "dominio propio" under Profile section text.
   - `export_custom_domains_map`: **PASS** - emitted `menu.example-restaurant.test /public-menu/demo-restaurant-barcelona` while domain set.
   - Contrast (UI colours): **N/A** - no new colour/chrome tokens in this MVP slice (standard Settings form field).
5. **Overall:** **PASS**
6. **Product owner feedback:** MVP Host mapping works end-to-end: Settings can set/clear a custom domain, reserved platform hosts are rejected, and resolve-host returns the tenant public menu path. Docs/handbook cover DNS and manual TLS; templates/ACME remain correctly deferred. Minor follow-up: align `docs/0120` (and handbook “Profile”) wording with the Contact Information tab where the field actually lives.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/api/public/resolve-host?host=satisfecho.de
   4. http://127.0.0.1:14202/api/public/resolve-host?host=menu.example-restaurant.test
   5. http://127.0.0.1:14202/api/public/resolve-host?host=nobody-byod-smoke.example.invalid
   6. http://127.0.0.1:14202/login?tenant=1
   7. http://127.0.0.1:14202/dashboard
   8. http://127.0.0.1:14202/my-shift
   9. http://127.0.0.1:14202/talk
   10. http://127.0.0.1:14202/staff/orders
   11. http://127.0.0.1:14202/waiter
   12. http://127.0.0.1:14202/tables
   13. http://127.0.0.1:14202/kitchen
   14. http://127.0.0.1:14202/bar
   15. http://127.0.0.1:14202/customers
   16. http://127.0.0.1:14202/settings
   17. http://127.0.0.1:14202/settings?section=contact
8. **Relevant log excerpts:**
```
GET /public/resolve-host?host=satisfecho.de → 404
GET /public/resolve-host?host=nobody-byod-smoke.example.invalid → 404
PUT /tenant/settings → 200 (set custom_domain)
GET /public/resolve-host?host=menu.example-restaurant.test → 200
PUT /tenant/settings → 400 (reserved satisfecho.de)
PUT /tenant/settings → 200 (clear)
pos-front: no TS/NG errors in window; tenant 1 custom_domain left NULL after cleanup
```
