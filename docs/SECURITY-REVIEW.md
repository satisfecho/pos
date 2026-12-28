# Security review (POS2)

This document records a structured security pass aligned with the project security plan: uploads exposure, authentication, tenant isolation (IDOR), public and payment surfaces, injection/SSRF, operations, and dependencies. **It is not a penetration test**; repeat after major releases.

## Architecture (auth and tenant boundary)

```mermaid
flowchart LR
  subgraph client [Client]
    SPA[Angular_SPA]
  end
  subgraph edge [Edge]
    Proxy[HAProxy_or_nginx]
  end
  subgraph api [API]
    FastAPI[FastAPI]
    JWT[JWT_cookies_or_Bearer]
    RBAC[permissions.py]
    DB[(Postgres)]
  end
  SPA --> Proxy --> FastAPI
  FastAPI --> JWT --> RBAC
  RBAC --> DB
```

- **Sessions:** Short-lived JWT in `HttpOnly` cookie `access_token`; refresh in `refresh_token` with separate `REFRESH_SECRET_KEY`. `PRODUCTION=true` sets `secure` cookies (`back/app/main.py`). Prod compose (`docker-compose.prod.yml`) sets `PRODUCTION=true` on **back** so amvara9 gets Secure cookies without relying on `config.env`. Staff browsers open `/ws/tenant/{id}` on the same origin so the upgrade sends that cookie; the access JWT is not placed in the WebSocket URL (#680).
- **Revocation:** `User.token_version` must match JWT claim (`back/app/security.py`). Staff WebSocket JWT validation uses the same lookup: `ws-bridge` asks `POST /internal/validate-staff-ws`, which rejects missing users and version-mismatched tokens. A previously issued staff access token cannot open `/ws/tenant/{id}` after password change or reset. Open staff sockets re-check the same helper about every 30 seconds and close when the session is no longer valid (#681).
- **RBAC:** `require_permission` / `require_role` on mutating routes (`back/app/permissions.py`).

## 1. Uploads and static files (fixed)

### Finding (remediated)

The app mounted `StaticFiles` on `/uploads` over the entire `uploads/` tree. Staff contract PDFs are stored under `uploads/{tenant_id}/contracts/`. Explicit routes existed only for `logo`, `header`, `products`, and `providers/.../products`, so **`GET /uploads/{tenant_id}/contracts/{filename}` was served publicly** without authentication.

### Remediation

- Added **`GET /uploads/{tenant_id}/contracts/{filename}`** handler that always returns **403**, registered **before** the `StaticFiles` mount (`back/app/main.py`).
- **Regression test:** `back/tests/test_uploads_security.py`.

### Residual notes

- **`/uploads/providers/{token}/...`:** Non-`products` paths could still be served by `StaticFiles` if files were placed there. Provider `token` is a UUID (`models.Provider`). Prefer keeping only `products/` under each token directory.
- **Path traversal:** Filename parameters on explicit routes reject `/`, `\`, and leading `.`. Tenant logo, header, and product serve (`GET /uploads/{tenant_id}/logo|header|products/{filename}`) and provider product images (`GET /uploads/providers/{token}/products/{filename}`) also use `Path.name` plus resolve/`is_relative_to(UPLOADS_DIR)` (code-scanning:#7, #8, #11). Rely on Starlette `StaticFiles` path normalization for the mount (avoid placing symlinks under `uploads/` in production).
- **Tenant logo SVG (#419):** `POST /tenant/logo` still allows `image/svg+xml`, but uploads go through allowlist sanitize (`app/svg_sanitize.py`) and script / event-handler / `javascript:` markup is rejected. Explicit `/uploads/.../logo|header|products` responses set `X-Content-Type-Options: nosniff`; SVG responses also use `Content-Disposition: attachment` and a restrictive CSP. Front embeds logos with `<img>` (not object/iframe). Regression: `back/tests/test_tenant_logo_svg.py`.
- **Product create / image replace (#686 / [GHSA-7j72-2g4f-rm4c](https://github.com/satisfecho/pos/security/advisories/GHSA-7j72-2g4f-rm4c)):** `POST /products` ignores client-supplied `id` and `image_filename` and assigns the product to the caller's tenant. A set `tax_id` must exist on that tenant (same check as product update). Replacing a product photo deletes only files that resolve inside `uploads/{tenant_id}/products/`. Other tenants' public images and shared `providers/` catalog files stay on disk. Regression: `back/tests/test_security_product_image_tenant_scope.py`.

## 2. Authentication and session security

| Topic | Assessment |
|--------|------------|
| JWT algorithm | HS256 from settings; no `alg=none` path. |
| Cookie flags | `httponly=True`, `samesite=lax`, `secure` when `PRODUCTION`. |
| CSRF | Same-origin SPA + `SameSite=Lax` reduces cross-site cookie use on POST from third-party sites. For future cross-site embeds, evaluate CSRF tokens or `SameSite=strict` for sensitive mutations. |
| `/users/me` | Uses `get_current_user_optional` - returns `null` for anonymous (no 401). Authenticated body is `UserResponse` (id, email, full_name, role, tenant_id, provider_id). Password hash, OTP secret, email-verify hash, and digest unsubscribe token are excluded from the table model (`exclude=True`) and are not in this schema. A staff `otp_pending` token is treated as unauthenticated here (`null`). |
| `/ws-token` | Returns the current staff access token for non-browser WebSocket clients; same-origin + CORS limits cross-site reads of the response body. Requires a completed staff access token (`get_current_user`). Staff `otp_pending` is rejected (#676). Staff UI authenticates `/ws/tenant/{id}` with the session cookie (#680). After JWT signature, completed-access type, and tenant id checks, `ws-bridge` confirms the user still exists and `token_version` matches via `POST /internal/validate-staff-ws` (#681). HAProxy and `ws-bridge` access logs redact `token=` query values and table path tokens. Regression: `ws-bridge/test_log_redact.py`, `ws-bridge/test_handshake_logs.py`, `ws-bridge/test_staff_ws_revocation.py`, `back/tests/test_staff_ws_token_version.py`. |
| Password reset | Raw token hashed (SHA-256) in DB; generic API messages to reduce enumeration; rate limits on reset endpoints (`back/app/main.py`). |
| OTP | `otp_pending` JWT type; TOTP verify with window 1. **Pending vs access (#676 / GHSA-4m3x-9fx6-92q4):** Password login with TOTP on still returns `otp_pending` (5 minutes). Staff and platform `get_current_user` / optional auth, and staff WebSocket JWT validation, accept only a completed access token (`type` `access`, or a legacy token with no type). `otp_pending` and other non-access types cannot call `/users/me` as a session, privileged staff/platform routes, `/ws-token`, or open `/ws/tenant/{id}`. `POST /token/otp` remains the only staff path that accepts `otp_pending`. Customer `customer_otp_pending` stays rejected on customer routes. New staff access JWTs include `type: access`. Regression: `back/tests/test_otp_pending_token_isolation.py`, `ws-bridge/test_jwt_access.py`. **Recovery codes (#400):** 8 single-use codes (`XXXX-XXXX`); SHA-256 hashes in `user_otp_recovery_code`; plaintext returned once on enable/regenerate; accepted on `POST /token/otp` as alternative to TOTP; do not log full codes. **Enforce staff 2FA (#481):** `tenant.require_staff_otp` (default off); owner/admin enable only after own OTP is on; staff without OTP get `otp_enrollment_required` (API whitelist + `/account/security`); disable blocked when enforced - use `POST /users/me/otp/reset`. See `docs/0101-enforce-staff-2fa.md`. **Setup while enabled (#654):** `POST /users/me/otp/setup` and `POST /customer/mfa/setup` reject when the second factor is already on (`otp_already_enabled` / `customer_mfa_already_enabled`) so a session cannot clear the enabled flag, rotate the live secret, or wipe recovery codes. First-time enrollment stays open. Re-enroll uses password-gated reset (staff) or disable then setup (customer). Tests: `back/tests/test_otp_setup_already_enabled.py`, `back/tests/test_customer_mfa.py`. **Customer portal MFA (#583):** secrets on `Customer` (`otp_secret` excluded from `/customer/me`); `customer_otp_pending` JWT; hashed codes in `customer_otp_recovery_code`; `POST /customer/mfa/verify` (TOTP or unused recovery). Staff pending tokens are not accepted. See `docs/0122-customer-portal-mfa.md`. |
| Refresh token | **Rotation + reuse detection (#597):** each login mints a `refresh_token_family` row; `POST /refresh` issues a new refresh JWT (`jti`) and persists it as `current_jti`. Presenting a spent jti in that family revokes the family (other devices keep their own families). Cookies stay `HttpOnly`, `SameSite=lax`, `secure` when `PRODUCTION`. `User.token_version` still globally invalidates JWTs (password change). Regression: `back/tests/test_refresh_token_rotation.py`. |

## 3. Multi-tenant IDOR (sampled)

- **Pattern:** Order mutations consistently filter `Order.tenant_id == current_user.tenant_id` (e.g. `DELETE /orders/{order_id}` in `main.py`).
- **Regression test:** `back/tests/test_security_tenant_idor_orders.py` - tenant A cannot delete tenant B’s order (expects 404).
- **Courier (2026-07):** `GET/POST /courier/orders…` require `get_current_courier_user` (courier role). List/detail/actions load orders with `Order.tenant_id == current_user.tenant_id`. Mutations (`accept` / `reject` / `picked_up` / `delivered`) only allow actions for unassigned orders or the courier’s own assignment - another courier on the same tenant cannot act on a peer’s order. Cross-tenant reads return 404.
- **Regression tests:** `back/tests/test_courier_orders.py` (tenant isolation, non-courier 403, `test_wrong_courier_cannot_act`).
- **Inventory purchase orders / suppliers (#508 / [GHSA-x42g-6676-69cj](https://github.com/satisfecho/pos/security/advisories/GHSA-x42g-6676-69cj)):** PO **create** and **update** reject `supplier_id` that is missing, soft-deleted, or owned by another tenant. Inventory item create/update apply the same check for `default_supplier_id`. PO **list / get / PDF** resolve supplier with an explicit tenant match so a planted cross-tenant id cannot leak name or contact fields. Patched in **2.3.12** (affected `< 2.3.12`). Advisory **published** 2026-12-06; CVE requested via GitHub (credit: Intelliapp AS / skeetd). Regression: `back/tests/test_security_po_supplier_tenant_scope.py`.
- **Tables / floors (#677 / [GHSA-6p6r-vv95-rm7v](https://github.com/satisfecho/pos/security/advisories/GHSA-6p6r-vv95-rm7v)):** Table **create**, **update**, and CSV **bulk-import confirm** reject a `floor_id` that is missing or owned by another tenant. Table **list** / **with-status** and other floor-default-waiter reads load floors and users with an explicit tenant match so a stored cross-tenant `floor_id` cannot leak waiter identity or apply another tenant's floor surcharge. Regression: `back/tests/test_security_table_floor_tenant_scope.py`.
- **Product create / tax / image files (#686 / [GHSA-7j72-2g4f-rm4c](https://github.com/satisfecho/pos/security/advisories/GHSA-7j72-2g4f-rm4c)):** Product create ignores client `id` / `image_filename`, scopes `tax_id` to the caller's tenant, and image replace deletes only that tenant's own product photos (not other restaurants' files or shared catalog images). Regression: `back/tests/test_security_product_image_tenant_scope.py`.
- **Recommendation:** When adding endpoints with resource IDs, always join or filter on `tenant_id` (or provider scope) in the same query that loads the resource; spot-check `get_current_user_optional` paths (e.g. public reservation create) for tenant_id validation.

## 4. Public surfaces, payments, abuse

| Area | Notes |
|------|--------|
| Table PIN / menu | Documented in `docs/0009-table-pin-security.md`. Table token is unique; PIN is 4-digit - rate-limit menu/order endpoints in production (`RATE_LIMIT_*`). Public `GET /public/table-lookup` confirms a presented table token and, for printed names, returns only non-secret hints (`qr_required`) without capability tokens (#653). Custom-domain Host scopes printed-name lookup to that tenant. Token-gated `/menu/{table_token}` actions still require the QR/link capability; dine-in place-order and guest quantity / remove / cancel require the table PIN (take-away and valid `staff_access` skip PIN, matching place-order). Shared orders may leave `Order.session_id` unset; when it is set, mutations still require a matching `session_id`. Guests cannot change or cancel paid or completed orders. Landing demo ordering uses `GET /public/demo-table` for tenant 1 Take Away only (prefers an active Take Away row). Tests: `back/tests/test_public_table_lookup.py`, `back/tests/test_guest_order_mutation_auth.py`. |
| Guest payments (Stripe / Revolut) | **Inbound signed webhooks** `POST /public/webhooks/stripe/{tenant_id}` and `POST /public/webhooks/revolut/{tenant_id}` ([#596](https://github.com/satisfecho/pos/issues/596)) verify tenant-scoped signing secrets (`Tenant.stripe_webhook_secret` / `revolut_webhook_secret`) with platform `STRIPE_WEBHOOK_SECRET` / `REVOLUT_WEBHOOK_SECRET` fallback - **not** `SAAS_STRIPE_WEBHOOK_SECRET` / `POST /saas/webhook`. Handlers mark paid only when amount, currency, and order id/metadata match the server-side order; duplicate events are idempotent. Browser `confirm-payment` / `confirm-revolut-payment` remain a retrieve fast path with the same settle rules. Unsigned or bad signatures → 400. Do not log raw webhook bodies. Read PaymentIntent metadata via `stripe_metadata_get` (stripe-python 16+ `StripeObject` has no `.get` - #427). Guest pay endpoints require **exactly one** of `table_token` or `public_order_token` + matching `order_id`. **Line quantity:** `OrderItemCreate.quantity` requires `ge=1` (#440 / GHSA-hm8g-49xv-2j5m) so guest create/merge cannot shrink payable totals; payment intents use server-side quantities. Tests: `back/tests/test_payment_security.py`. |
| Public waiting list | **Create:** `POST /public/tenants/{tenant_id}/waiting-list` - unauthenticated; tenant-scoped. Accepts guest **PII** (name, E.164 phone) + party size; stores client IP/UA on the entry. **Rate-limited** separately: `RATE_LIMIT_WAITING_LIST_PER_HOUR` (default **10/hour/IP**) - see `docs/0020-rate-limiting-production.md`. No public token / status page (staff contact the guest; staff APIs use `reservation:read` / `reservation:write`). Feature guide: `docs/0011-table-reservation-user-guide.md`. |
| Public Satisfecho Delivery | **Create:** `POST /public/tenants/{tenant_id}/satisfecho-delivery` - unauthenticated; **rate-limited** (`@public_menu_ip_limit`, same bucket as public menu - see `docs/0020-rate-limiting-production.md`). Requires address + E.164 phone. **Item IDs (#304):** each line `product_id` may be a tenant-scoped public-menu **`TenantProduct.id`** (resolved to the linked `Product` via `delivery_order_service`) or a legacy **`Product.id`**; both paths require `tenant_id` match - cross-tenant IDs must not resolve. On create, validates **postal and/or radius** coverage (`validate_delivery_coverage`); **delivery fee** is snapshotted on the order from tenant settings. Returns signed `public_order_token` (**24h** - pay + track) and payment hints (`stripe_publishable_key`, `revolut_configured` - publishable only). Kitchen/inventory notify is **deferred until payment succeeds**. **Config (no secrets):** `GET /public/tenants/{tenant_id}/satisfecho-delivery-config` - fee + coverage hints; same IP rate limit. **Track:** `GET /public/orders/{order_id}/delivery-status?public_order_token=` - token-gated coarse status only (no maps); same IP rate limit. Staff create (`POST /orders/satisfecho-delivery`) is authenticated and notifies immediately. Feature doc: `docs/0053-satisfecho-delivery-order-channel.md`. Tests: `back/tests/test_public_satisfecho_delivery.py` (incl. `test_public_create_accepts_tenant_product_menu_ids` for #304). |
| Delivery marketplace webhooks | `POST /public/webhooks/delivery/{webhook_token}` - **inbound** marketplace ingest (not a payment webhook). Auth is the **per-integration URL token** (`webhook_ingest_token`); unknown token → 404. Resolves one `DeliveryMarketplaceIntegration` → that row’s `tenant_id` only (no cross-tenant create). Rate-limited with the public-menu IP bucket. Adapter parse is stub-oriented until provider signatures exist - treat token secrecy + TLS + rate limit as the current control plane. Event logs store summaries/keys, not raw secrets. |
| Restaurant groups | Authenticated **owner/admin** only (`/restaurant-group` create / join / leave / settings). **`join_code`** is a **capability secret** for the group (anyone with the code can attach their tenant). Optional `share_products` / `share_customers` expand product/customer visibility across member tenants - treat join-code leakage and share flags as cross-tenant data-boundary controls. Feature doc: `docs/0054-restaurant-groups.md`. Tests: `back/tests/test_restaurant_groups.py`. |
| Courier API | Authenticated courier role only; tenant-scoped list/detail/actions (see §3). Exposes delivery address/phone to couriers on the tenant - expected for fulfillment; do not broaden to other roles without review. |
| SaaS signup paywall | Platform monetization of Satisfecho (not guest order Stripe). When `SAAS_PAYWALL_ENABLED=true`, middleware returns **402** `saas_subscription_required` for authenticated tenant staff on non-exempt paths (`back/app/saas_billing.py` / `saas_paywall_middleware` in `main.py`). Exempt prefixes include auth, `/saas/*`, `/onboarding/*`, `/products/*` (signup priming), `/users/me*`, `/public/*`, `/menu/*`, `/provider/*`, `/platform/*`, `/courier/*`. Checkout uses platform `STRIPE_SECRET_KEY` + optional `SAAS_STRIPE_PRICE_ID`. Entitlement: **`POST /saas/confirm-checkout`** (fast path) and **`POST /saas/webhook`** (signed with `SAAS_STRIPE_WEBHOOK_SECRET`) for `checkout.session.completed` / `customer.subscription.*`. Feature doc: `docs/0052-saas-signup-paywall.md`. Tests: `back/tests/test_saas_billing.py`. |
| Rate limiting | `slowapi` + Redis; client IP from **first** `X-Forwarded-For` hop - **trust only when the edge proxy strips/spoof-proof headers** (see HAProxy config). Delivery create, **satisfecho-delivery-config**, **delivery-status**, and delivery webhooks share the public-menu IP bucket (track-page polling counts against the same budget). Public waiting-list create uses its own per-IP hour bucket (`RATE_LIMIT_WAITING_LIST_PER_HOUR`). |
| Login CAPTCHA | Self-hosted SVG text challenge after **N** failed `POST /token` attempts per IP (default 3; `LOGIN_CAPTCHA_*` env). No third-party provider. Additive to login rate limits - `docs/0020`, #452. |
| Reservation delay notice | Extra Redis counter per IP + reservation id. |
| API docs / OpenAPI (#422) | With `PRODUCTION=true`, FastAPI does **not** mount `/docs`, `/redoc`, or `/openapi.json` (anonymous → 404), so production does not publish the full API surface. Dev keeps docs for `test:api-docs`. Opt-in remount: `ENABLE_API_DOCS=true`. Prod HAProxy health uses `/health`, not `/docs`. Tests: `back/tests/test_api_docs_production.py`. |
| Tenant MCP (#494) | Optional Streamable HTTP `/mcp` with **hashed** `smcp_` integration keys (Bearer only; never query). Tenant enable default **off**; platform kill switch `MCP_PLATFORM_ENABLED`. Scopes `mcp:read` / `mcp:write_menu` (allowlisted tools only - not a full API proxy). Tenant resolved from key only. Audit log without secrets. Dedicated Redis/SlowAPI buckets (`RATE_LIMIT_MCP_*`). Key manage: owner always; admin if tenant setting. Docs: `docs/0108-tenant-mcp.md`. Tests: `back/tests/test_tenant_mcp.py`. |

### Residual risks (delivery / SaaS / courier)

- **Unpaid public delivery orders:** Create persists an order before pay; kitchen is deferred. **TTL cleanup implemented** (default **2h** unpaid-create cleanup - shorter than the **24h** `public_order_token` used for pay + track): `python -m app.seeds.cleanup_unpaid_public_delivery` cancels tagged public creates (`session_id=public_satisfecho_delivery`) that stay unpaid; staff creates are never cleaned. See `docs/0053-satisfecho-delivery-order-channel.md`. Rate limits still cap create / config / track-poll rate.
- **Dual product ID space on public delivery create:** Intentional for catalog menus (`TenantProduct.id` vs `Product.id`). Control remains tenant-bound resolution - do not accept cross-tenant IDs; keep the #304 regression test green when changing line resolution.
- **Webhook token = capability:** Anyone with the ingest URL can post orders into that integration until provider request signatures are added. Rotate tokens if leaked; keep integrations disabled when unused.
- **Courier PII:** Couriers on a tenant can see open delivery address/phone for Available + Mine - intentional; staff should only grant the courier role to trusted drivers.
- **SaaS webhook ops:** `POST /saas/webhook` verifies Stripe signatures (`SAAS_STRIPE_WEBHOOK_SECRET`). Keep `SAAS_PAYWALL_ENABLED=false` until platform keys, webhook endpoint, and ops runbook are ready in the target environment.
- **Guest payment webhook ops:** Point each restaurant Stripe/Revolut account at `/api/public/webhooks/stripe/{tenant_id}` and `/api/public/webhooks/revolut/{tenant_id}` with that tenant’s signing secret in Settings. Shared demo Stripe may use platform `STRIPE_WEBHOOK_SECRET`. Do not reuse `SAAS_STRIPE_WEBHOOK_SECRET` for guest events.
- **Shared Stripe env vars:** Platform `STRIPE_*` serve both optional guest-payment fallback and SaaS Checkout - do not log them; separate live keys from tenant guest keys in production when possible. Guest webhook signing secrets are stored on `Tenant` (masked in Settings API).

## 5. Injection, SSRF, file handling

- **SQL:** Prefer SQLModel/ORM; migrations use raw SQL (offline). Grep for ad-hoc `text(` when changing data access.
- **HTML / print:** Staff contract merge escapes placeholder values with `html.escape` (`staff_contract_template_merge.py`). Template HTML is trusted admin content.
- **Uploads:** Image routes validate type/size; contract PDF max size enforced in `staff_contract_routes.py`.
- **SSRF:** Review any new feature that fetches user-supplied URLs server-side (allowlist + timeout). **BYOD HTTP ownership (#581):** `POST /tenant/settings/custom-domain/verify` may GET `https://<saved-hostname>/.well-known/satisfecho-domain-verification` (HTTP fallback). The hostname is DNS-resolved first; the fetch is refused if any address is non-public (loopback, RFC1918, CGNAT, link-local / metadata-style, IPv6 unique-local, multicast, reserved). The TCP connection is pinned to a resolved public IP with SNI/Host of the original name. HTTPS uses TLS 1.2+ only. Redirects are not followed. Timeouts stay short. Response bodies and challenge tokens are not logged. DNS TXT remains the preferred proof. Tests: `back/tests/test_tenant_custom_domain.py`.

## 6. Secrets, config, logging

- **Never commit** real `config.env`. Production must override `SECRET_KEY`, `REFRESH_SECRET_KEY`, DB password, payment secrets (`config.env.example` documents variables). When `PRODUCTION=true`, Settings **refuses to start** if `SECRET_KEY` or `REFRESH_SECRET_KEY` still starts with `CHANGE_THIS` (covers example defaults and Settings field defaults). **`pos-ws-bridge` must use the same `SECRET_KEY` as `pos-back`** (shared `--env-file config.env`); production compose also sets `PRODUCTION=true` on the bridge so a placeholder refuses boot (#532). Dev/local may keep placeholders. Virgin deploy via `scripts/deploy-amvara9.sh` generates random keys. Tests: `back/tests/test_secret_key_production.py`, `ws-bridge/test_secret_key.py`.
- **SaaS / platform Stripe:** `SAAS_PAYWALL_ENABLED`, `SAAS_TRIAL_DAYS`, `SAAS_PLAN_PRICE_CENTS`, `SAAS_PLAN_CURRENCY`, `SAAS_STRIPE_PRICE_ID`, `SAAS_STRIPE_WEBHOOK_SECRET`, plus platform `STRIPE_SECRET_KEY` / `STRIPE_PUBLISHABLE_KEY` (documented in `config.env.example`). These are **platform** billing secrets - distinct from per-tenant guest payment keys stored on `Tenant`.
- **Delivery webhook tokens:** Stored on `DeliveryMarketplaceIntegration.webhook_ingest_token`; treat like API keys (unique, rotatable). Do not put them in client-side marketing sites or commit them.
- **Logging:** Avoid logging full request bodies, passwords, tokens, cookies, or Stripe/SaaS secrets; follow existing log patterns (delivery event logs already avoid raw secret dumps). Production HAProxy uses a custom `log-format` that redacts `token=` query values (#680). `ws-bridge` handshake and uvicorn access lines do the same.
- **Edge:** Terminate TLS at proxy; set `CORS_ORIGINS` to exact front-end origin(s) in production. When `PRODUCTION=true`, Settings **refuses to start** if `CORS_ORIGINS` is empty or contains `*` (credentialed CORS must use an allowlist; same-origin public menus do not need a wildcard). Dev may use `*` (e.g. `./run.sh` LAN). Tests: `back/tests/test_cors_origins_production.py`.

## 7. Dependencies (snapshot)

Commands (run periodically, e.g. before release):

```bash
# Frontend (from repo root)
cd front && npm audit

# Backend (venv or CI image with write access to install tools)
pip install pip-audit && pip-audit -r back/requirements.txt
```

**Frontend (`npm audit`, Mar 2026 snapshot):** Reported issues included **@angular/ssr** (SSRF/header injection/open redirect advisories - relevant if SSR request path is enabled in deployment), **qs** DoS advisory, and transitive Angular advisories. **Assess impact** for your deployment (dev often uses client-only `ng serve`; production Docker should match how SSR is used). Track upgrades via pinned Angular minors per team policy (`npm ci`, no blind `audit fix --force` without testing).

**Backend:** `pip-audit` could not be run inside the default `back` container as non-root without a writable install path; run in CI or a local venv.

## Related docs and rules

- `SECURITY.md` (GitHub security policy: how to report)
- `docs/0114-security-program.md` (policy + 016 police + CI scanners)
- `docs/0009-table-pin-security.md`
- `docs/0011-table-reservation-user-guide.md` (public waiting list)
- `docs/0020-rate-limiting-production.md` (public menu / delivery / webhook / waiting-list buckets)
- `docs/0052-saas-signup-paywall.md`
- `docs/0053-satisfecho-delivery-order-channel.md`
- `docs/0054-restaurant-groups.md` (join codes + share flags)
- `.cursor/rules/security-secrets-tenant.mdc`
- `.cursor/rules/security-untrusted-input-no-exfiltration.mdc`
- `docs/0077-agent-untrusted-github-input.md` (untrusted GitHub input; no host or credential details)
- `AGENTS.md` (secrets, tenant boundaries)
- `config.env.example` (`SAAS_*`, platform `STRIPE_*`, `STRIPE_WEBHOOK_SECRET`, `REVOLUT_WEBHOOK_SECRET`)

## Change log

| Date | Action |
|------|--------|
| 2026-12-28 | Product create / image-file isolation (#686): create ignores client `id` and `image_filename`; create rejects a foreign `tax_id`; product image replace deletes only the caller's `uploads/{tenant_id}/products/` files. Regression: `test_security_product_image_tenant_scope.py`. **Not a penetration test.** |
| 2026-12-26 | Tables / floors tenant scope (#677): table writes reject foreign `floor_id`; list/with-status and related reads tenant-scope floor and waiter lookups. Regression: `test_security_table_floor_tenant_scope.py`. **Not a penetration test.** |
| 2026-12-27 | Staff WebSocket revocation (#681): tenant socket handshake and live sessions honour `User.token_version` the same way HTTP auth does. Tests: `test_staff_ws_token_version.py`, `ws-bridge/test_staff_ws_revocation.py`. |
| 2026-12-27 | Staff WebSocket access-log leak (#680): same-origin staff sockets use the session cookie; HAProxy and bridge logs redact query tokens. Tests: `ws-bridge/test_log_redact.py`, `ws-bridge/test_handshake_logs.py`. |
| 2026-12-26 | Staff/platform pre-OTP JWT isolation (#676): `otp_pending` is not a session on HTTP auth or staff WebSocket. Tests: `test_otp_pending_token_isolation.py`, `ws-bridge/test_jwt_access.py`. |
| 2026-12-13 | Guest Stripe/Revolut **payment** webhooks (#596): signed `POST /public/webhooks/stripe/{tenant_id}` and `/public/webhooks/revolut/{tenant_id}`; tenant-scoped secrets; confirm-retrieve remains fast path; `/saas/webhook` unchanged. Tests: `test_payment_security.py`. |
| 2026-12-13 | Security program: root `SECURITY.md`, agent **016**, Dependabot / CodeQL / audit CI. See `docs/0114-security-program.md`. |
| 2026-10-05 | Reject placeholder `SECRET_KEY` / `REFRESH_SECRET_KEY` when `PRODUCTION=true` (#423); `test_secret_key_production.py`. |
| 2026-10-05 | API docs hardening (#422): unmount `/docs` `/redoc` `/openapi.json` when `PRODUCTION=true` unless `ENABLE_API_DOCS`; `test_api_docs_production.py`. |
| 2026-10-05 | Tenant logo SVG (#419): sanitize on upload; nosniff / attachment / CSP on SVG serve; `test_tenant_logo_svg.py`. |
| 2026-03-26 | Blocked public `/uploads/.../contracts/...`; added tests; initial `SECURITY-REVIEW.md`. |
| 2026-07-22 | Delta pass for Satisfecho Delivery public create + `public_order_token` pay, marketplace delivery webhooks, courier fulfillment IDOR, and SaaS paywall middleware / platform Checkout. Clarified: still **no** inbound Stripe/Revolut *payment* webhooks; delivery ingest webhooks exist. Linked regression tests and residual risks. **Not a penetration test.** |
| 2026-07-22 | SaaS: added signed `POST /saas/webhook` (`SAAS_STRIPE_WEBHOOK_SECRET`) for subscription lifecycle sync; residual risk updated from “no webhook” to ops readiness. Guest payment webhooks still absent. |
| 2026-07-23 | Delta for **2.1.32 / #306**: documented zone/fee validation on public create, `GET …/satisfecho-delivery-config`, token-gated `GET …/delivery-status` (track), and corrected `public_order_token` lifetime to **24h** (unpaid create TTL remains **2h**). Spot-checked `@public_menu_ip_limit` on config + status. **Not a penetration test.** |
| 2026-07-23 | Delta for **#304**: Public Satisfecho Delivery create item IDs may be `TenantProduct.id` (resolved to linked `Product`) or legacy `Product.id`, both tenant-bound; residual note on dual ID space; cite `test_public_create_accepts_tenant_product_menu_ids`. **Not a penetration test.** |
| 2026-07-23 | Delta: documented **public waiting list** (`POST /public/tenants/{tenant_id}/waiting-list` - PII, `RATE_LIMIT_WAITING_LIST_PER_HOUR`, no public token page) and **restaurant groups** (`join_code` as capability secret; `share_products` / `share_customers` cross-tenant visibility; owner/admin only). Linked `docs/0011`, `docs/0020`, `docs/0054`, `test_restaurant_groups.py`. **Not a penetration test.** |
| 2026-12-05 | Delta for **#494 tenant MCP**: hashed Bearer keys, scopes, audit, dedicated `RATE_LIMIT_MCP_*`, platform/tenant kill switches; allowlisted tools only. Linked `docs/0108-tenant-mcp.md`, `test_tenant_mcp.py`. **Not a penetration test.** |
| 2026-12-05 | Delta for **#508 inventory PO supplier tenant scope**: update paths reject foreign `supplier_id` / `default_supplier_id`; list/get/PDF resolve supplier with tenant match. Regression: `test_security_po_supplier_tenant_scope.py`. **Not a penetration test.** |
| 2026-12-06 | Published **GHSA-x42g-6676-69cj** (affected `< 2.3.12`, patched `2.3.12`); requested CVE; credit Intelliapp AS / skeetd. |
