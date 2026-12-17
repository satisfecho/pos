# Plan: reduce `back/app/main.py` size (#601)

**Status:** Plan + slices 1-13 shipped; slice 14 (auth / OTP / onboarding) shipped. Prefer baby steps; do not big-bang split.

## Inventory (2026-12-16)

| Metric | Value |
|--------|-------|
| `main.py` lines (before first slice) | ~20,322 |
| `main.py` lines (after loyalty slice) | ~20,459 (was ~21,035 before this slice) |
| `main.py` lines (after provider portal slice) | ~20,202 |
| `main.py` lines (after courier portal slice) | ~19,827 |
| `main.py` lines (after translations / i18n slice) | ~19,736 |
| `main.py` lines (after taxes / IVA slice) | ~19,576 |
| `main.py` lines (after floors slice) | ~19,278 |
| `main.py` lines (after schedule / working plan slice) | ~18,382 |
| `main.py` lines (after staff products 9a slice) | ~17,681 |
| `main.py` lines (after catalog / providers / tenant-products 9b slice) | ~16,820 |
| `main.py` lines (after tables / table session 10 slice) | ~15,561 |
| `main.py` lines (after public menu / draft cart / call waiter 11 slice) | ~13,638 |
| `main.py` lines (after public tenants / resolve-host / waiting-list 12 slice) | ~12,390 |
| `main.py` lines (after tenant settings 13 slice) | ~10,416 |
| `main.py` lines (after auth / OTP / onboarding 14 slice) | ~9,359 |
| `@app.*` route handlers still in `main.py` | ~114 after auth extraction |
| Already extracted `*_routes.py` / routers | ~39 modules (… + `auth_routes`, …) |
| Pattern in use | `APIRouter` + `app.include_router(...)` near app bootstrap; keep HTTP paths and auth identical |

### Major sections still in `main.py` (approx line spans / size)

Ordered by approximate size (largest first). Spans drift as slices move out; use section banners (`# ============ …`) as anchors, not hard line numbers in other docs.

| Domain | Approx size | Notes |
|--------|-------------|-------|
| Orders (staff protected) | ~3,050 lines | Highest coupling (status, pay, fiscal, loyalty earn, KDS) |
| Reservations (+ waiting list staff bits) | ~2,650 lines | Public + staff; email/WhatsApp side effects |
| Tenant settings | 13 done → `tenant_settings_routes.py` | Settings/opening-hours/kitchen/logo; product image helpers stay in `main` |
| Auth / register / token / OTP / onboarding | 14 done → `auth_routes.py` | Cookie/security sensitive; captcha, logout, `/users/me`, ws-token included |
| Public tenants / resolve / waiting-list public | 12 done → `public_tenant_routes.py` (+ `public_tenant_helpers.py`) | Host resolve, public tenant payloads; staff waiting-list CRUD stays in `main` |
| Public menu + draft cart + call waiter | 11 done → `public_menu_routes.py` (+ `public_menu_helpers.py`) | `/menu/{table_token}*`; public order-item modify still in `main` (slice 16) |
| Schedule (working plan) | done → `schedule_routes.py` | Staff `/schedule` CRUD, export, planned-vs-actual, compliance |
| Tables + table session | 10 done → `table_routes.py` (+ `table_helpers.py`) | CRUD, with-status, groups, activate/close/PIN/assign-waiter/staff-menu-token |
| Products (staff) | 9a+9b done → `product_routes` / `catalog_routes` / `providers_routes` / `tenant_product_routes` | CRUD + questions + catalog/providers/tenant-products; image uploads still in `main` |
| Club loyalty HTTP | done → `loyalty_routes.py` | Staff `/loyalty` + public loyalty/passkit; order-linked redeem still in `main` |
| Provider portal | done → `provider_portal_routes.py` | `/provider/me`, catalog, products CRUD; image upload still in `main` |
| Courier portal | done → `courier_routes.py` | Courier-scoped auth; `_order_channel_value` remains in `main` (shared) |
| Translations / i18n | done → `translation_routes.py` | Staff `/i18n` CRUD; `TranslationService` still used from menu/public paths |
| Taxes (IVA) | done → `tax_routes.py` | Staff `/taxes` CRUD; default_tax_id / product tax stay in helpers/`main` |
| Floors | done → `floor_routes.py` | Staff `/floors` CRUD + assign-waiter; public bookable-floor helpers stay in `main` |
| Catalog / providers / tenant-products | 9b done → `catalog_routes` / `providers_routes` / `tenant_product_routes` | Staff read/CRUD; image uploads stay in `main` |

**Keep in `main.py` for now:** FastAPI `app` construction, lifespan, CORS/middleware, SaaS paywall middleware, uploads mounts and deny routes, `/health*`, and thin `include_router` wiring.

## Goals and non-goals

**Goals**

- Shrink `main.py` so domain work is reviewable.
- Preserve HTTP paths, OpenAPI operation behaviour, tenant scoping, and rate limits.
- One cohesive slice per change; pytest for that domain before the next slice.

**Non-goals**

- Renaming public URLs or operation ids for “cleaner” routers.
- Moving SQLModel models out of `models.py` in the same change.
- Extracting orders/reservations first (too coupled).

## Extraction rules (every slice)

1. New module: `back/app/<domain>_routes.py` (or extend an existing router module when the prefix already matches).
2. Use `APIRouter`; register with `app.include_router(..., prefix=..., tags=...)`.
3. Import deps from `security`, `permissions`, `db`, `rate_limits`, and domain services - not from `main`.
4. If a private helper in `main` is needed by the slice only, move it with the slice; if shared by many sections, leave it or extract to a small util module in a separate change.
5. No behaviour change: same status codes, soft-delete rules, permission names.
6. Run the domain pytest file(s) + `GET /health` smoke after the move.
7. Update this doc’s inventory and the feature doc for that domain if paths/module names are listed.

## Ordered low-risk slices

Do **in this order** unless a later slice becomes obviously safer after earlier moves.

| # | Slice | Target module | Why low risk | Approx gain |
|---|--------|---------------|--------------|-------------|
| 1 | Staff `/promos` CRUD | `promo_routes.py` | Logic in `promo_service`; 4 routes; tests in `test_price_promotions.py` | **Done** (~70 lines) |
| 2 | Staff `/loyalty/*` (+ public loyalty/passkit HTTP) | `loyalty_routes.py` | Service layer exists; order-linked `/orders/.../loyalty*` stays in `main` | **Done** (~580 lines) |
| 3 | Provider portal `/provider/me` (+ catalog/product provider routes if clean) | `provider_portal_routes.py` | Provider-scoped auth already in `security` | **Done** (~250 lines; image upload remains in `main`) |
| 4 | Courier portal `/courier/*` | `courier_routes.py` | Courier-scoped auth; smaller than orders | **Done** (~390 lines; shared `_order_channel_value` stays in `main`) |
| 5 | Translations `/i18n` / translation CRUD | `translation_routes.py` | Small, permission-gated | **Done** (~110 lines) |
| 6 | Taxes (IVA) | `tax_routes.py` | Bounded CRUD | **Done** (~160 lines) |
| 7 | Floors | `floor_routes.py` | Bounded | **Done** (~300 lines incl. write helpers) |
| 8 | Schedule / working plan | `schedule_routes.py` | Large but domain-clear | **Done** (~895 lines) |
| 9 | Staff products / catalog / providers / tenant-products | split `product_*_routes.py` | Medium; shared image helpers | **9a+9b done** (staff `/products` + catalog/providers/tenant-products); image uploads remain in `main` |
| 10 | Tables + table session | `table_routes.py` | Depends on order helpers - after product/schedule calm | **Done** (~1,250 lines; shared helpers → `table_helpers.py`) |
| 11 | Public menu + draft cart + call waiter | `public_menu_routes.py` | High traffic; extract after helpers stabilize | **Done** (~1,900 lines; helpers → `public_menu_helpers.py`) |
| 12 | Public tenants / resolve-host / public waiting-list | `public_tenant_routes.py` | Host/BYOD sensitive; careful tests | **Done** (~1,250 lines; helpers → `public_tenant_helpers.py`) |
| 13 | Tenant settings | `tenant_settings_routes.py` | Huge; split by sub-prefix if needed | **Done** (~2,095 lines; product image helpers stay in `main`) |
| 14 | Auth / OTP / onboarding checklist HTTP | `auth_routes.py` | Cookie/security sensitive; last among “small” domains | **Done** (~1,050 lines) |
| 15 | Reservations | `reservation_routes.py` | Very large; needs shared availability helpers extracted first | ~2,650 lines |
| 16 | Orders + public order modify + guest payments | `order_routes.py` (+ keep webhook module) | Largest; only after tables/menu helpers live outside `main` | ~3,700+ lines |

## First slice (shipped with this plan)

- **Moved:** `GET/POST /promos`, `PUT/DELETE /promos/{promo_id}` into `back/app/promo_routes.py`.
- **Wired:** `app.include_router(promo_router, prefix="/promos", tags=["Promotions"])`.
- **Unchanged:** Menu decoration and line pricing still call `promo_service` from `main.py` (and elsewhere). Soft-delete on DELETE unchanged.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_price_promotions.py -q` and `curl` `/health`.

## Second slice (#624)

- **Moved:** staff `/loyalty/program`, `/loyalty/memberships*`; public `/public/tenants/{id}/loyalty*`, `/public/loyalty/members*`, `/public/passkit/v1/*` into `back/app/loyalty_routes.py`.
- **Wired:** `app.include_router(loyalty_router, prefix="/loyalty", tags=["Loyalty"])` and `app.include_router(loyalty_public_router, tags=["Loyalty"])`.
- **Unchanged:** `/orders/{order_id}/loyalty-membership` and `/orders/{order_id}/loyalty/redeem`; earn-on-paid still calls `loyalty_svc` from order handlers in `main.py`.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_club_loyalty.py tests/test_loyalty_wallet.py -q` and `curl` `/health`.

## Third slice (#625)

- **Moved:** `GET/PUT /provider/me`, `GET /provider/catalog`, `GET/POST /provider/products`, `PUT/DELETE /provider/products/{id}` into `back/app/provider_portal_routes.py`.
- **Wired:** `app.include_router(provider_portal_router, prefix="/provider", tags=["Provider"])`.
- **Unchanged:** `POST /provider/products/{id}/image` stays in `main.py` (shared `optimize_image` / raster helpers); staff `/providers/*` and `/register/provider` stay in `main`.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_provider_portal_api.py tests/test_personal_providers_api.py tests/test_provider_images.py -q` and `curl` `/health`.

## Fourth slice (#626)

- **Moved:** `GET /courier/me`, `GET /courier/orders`, `GET /courier/orders/{order_id}`, `POST /courier/orders/{order_id}/actions` into `back/app/courier_routes.py` (helpers moved with the slice).
- **Wired:** `app.include_router(courier_router, prefix="/courier", tags=["Courier"])`.
- **Unchanged:** staff `/users/couriers` and order assignment fields stay in `main.py`; shared `_order_channel_value` stays in `main` (public delivery / order payloads).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_courier_orders.py -q` and `curl` `/health`.

## Fifth slice (#627)

- **Moved:** `GET/PUT /i18n/{entity_type}/{entity_id}` into `back/app/translation_routes.py`.
- **Wired:** `app.include_router(translation_router, prefix="/i18n", tags=["Translations"])`.
- **Unchanged:** `TranslationService` usage for public/menu display fields stays in `main.py`.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_report_export_i18n.py -q` (related i18n helpers) and `curl` `/health`; spot-check OpenAPI `/i18n` paths.

## Sixth slice (#628)

- **Moved:** `GET/POST /taxes`, `PUT/DELETE /taxes/{tax_id}` into `back/app/tax_routes.py`.
- **Wired:** `app.include_router(tax_router, prefix="/taxes", tags=["Taxes"])`.
- **Unchanged:** Tenant `default_tax_id` settings, product tax assignment, and order-line tax math stay in `main.py` / domain helpers.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_default_tax_settings.py -q` and `curl` `/health`; spot-check OpenAPI `/taxes` paths.

## Seventh slice (#629)

- **Moved:** `GET/POST /floors`, `PUT/DELETE /floors/{floor_id}`, `PUT /floors/{floor_id}/assign-waiter` into `back/app/floor_routes.py` (plus seating_zone / decorations write helpers used only by those routes).
- **Wired:** `app.include_router(floor_router, prefix="/floors", tags=["Floors"])`.
- **Unchanged:** Public bookable-floor helpers (`_bookable_floors_for_public`, seating preference matching) stay in `main.py` for reservations / public book.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_delete_floor_api.py tests/test_floor_decorations.py tests/test_floor_surcharge.py -q` and `curl` `/health`; spot-check OpenAPI `/floors` paths.

## Eighth slice (#630)

- **Moved:** `GET/POST /schedule`, `GET/PUT/DELETE /schedule/{shift_id}`, `POST /schedule/bulk`, `POST /schedule/copy-week`, `GET /schedule/notification`, `GET /schedule/export`, `GET /schedule/plan-users`, `GET /schedule/planned-vs-actual` (+ export), `GET /schedule/compliance-summary` into `back/app/schedule_routes.py` (helpers moved with the slice).
- **Wired:** `app.include_router(schedule_router, prefix="/schedule", tags=["Schedule"])`.
- **Unchanged:** Tenant opening-hours schedule (`/tenant/opening-hours/schedule*`) stays in `main.py`; attendance / work-session clock routes stay elsewhere.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_schedule_auth.py tests/test_schedule_bulk.py tests/test_schedule_copy_week.py tests/test_schedule_export.py -q` and `curl` `/health`; spot-check OpenAPI `/schedule` paths.

## Ninth slice (#631) - 9a staff products

- **Moved:** `GET/POST /products`, `PUT/DELETE /products/{product_id}`, `DELETE /products/all`, product questions CRUD + reorder into `back/app/product_routes.py`. Shared price helper → `back/app/product_pricing.py` (`price_cents_from_tenant_product_row`; `main` keeps a `_price_cents_from_tenant_product_row` alias for menu/order paths).
- **Wired:** `app.include_router(product_router, prefix="/products", tags=["Products"])` (bulk-import router unchanged under `/products/bulk-import`).
- **Unchanged (at 9a ship):** `POST /products/{id}/image` and `POST /provider/products/{id}/image` stayed in `main.py`; staff `/catalog*`, `/providers*`, `/tenant-products*` moved in 9b (#632).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_list_products_image_backfill.py tests/test_products_delete_all.py tests/test_product_customization.py tests/test_product_bulk_import.py tests/test_tenant_product_price_not_null.py -q` and `curl` `/health`; spot-check OpenAPI `/products` paths.

## Ninth slice (#632) - 9b catalog / providers / tenant-products

- **Moved:** `GET /catalog`, `GET /catalog/categories`, `GET /catalog/{id}` into `back/app/catalog_routes.py`; staff `GET/POST /providers`, `GET/PATCH /providers/{id}`, `GET/POST /providers/{id}/products` into `back/app/providers_routes.py`; `GET/POST /tenant-products`, `PUT/DELETE /tenant-products/{id}` into `back/app/tenant_product_routes.py`.
- **Wired:** `app.include_router(catalog_router, prefix="/catalog", tags=["Catalog"])`, `providers_router` under `/providers` (`tags=["Providers"]`), `tenant_product_router` under `/tenant-products` (`tags=["Tenant products"]`).
- **Unchanged:** `POST /products/{id}/image` and `POST /provider/products/{id}/image` stay in `main.py` (shared `optimize_image` / raster helpers).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_personal_providers_api.py tests/test_provider_portal_api.py tests/test_provider_images.py tests/test_tenant_product_price_not_null.py tests/test_link_demo_products_to_catalog.py tests/test_list_products_image_backfill.py tests/test_tenant_subcategories.py tests/test_category_normalize.py tests/test_restaurant_groups.py -q` and `curl` `/health`; spot-check OpenAPI `/catalog`, `/providers`, `/tenant-products` paths.

## Tenth slice (#633) - tables + table session

- **Moved:** `GET/POST /tables`, `GET /tables/with-status`, `PUT/DELETE /tables/{id}`, `POST /tables/{id}/combine-open-orders`, `POST /table-groups`, `DELETE /table-groups/{id}`, `POST /tables/{id}/activate|close|regenerate-pin`, `PUT /tables/{id}/assign-waiter`, `GET /tables/{id}/staff-menu-token` into `back/app/table_routes.py`. Shared group/status helpers → `back/app/table_helpers.py` (aliases remain in `main` for reservation capacity). `get_requested_language` → `language_service.py` (main keeps `_get_requested_language` alias).
- **Wired:** `app.include_router(table_router, prefix="/tables", tags=["Tables"])` and `table_groups_router` under `/table-groups` (`tags=["Tables"]`).
- **Unchanged:** `/internal/validate-table/{token}`, public `/menu/{table_token}*`, `/tables/bulk-import*`, staff menu token sign/verify helpers (still in `main`; routes lazy-import sign). Close-table reservation side effects lazy-import from `main` (same pattern as courier `publish_order_update`).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_delete_table_api.py tests/test_tables_with_status_operational.py tests/test_combine_table_open_orders.py tests/test_table_groups_join_busy.py tests/test_table_groups_slowapi_subprocess.py tests/test_close_table_finishes_seated_reservation.py tests/test_import_tables_csv.py tests/test_public_table_lookup.py -q` and `curl` `/api/health`; spot-check OpenAPI `/tables` and `/table-groups` paths.

## Eleventh slice (#634) - public menu + draft cart + call waiter

- **Moved:** `GET /menu/{table_token}`; draft cart `GET/POST/PUT/DELETE /menu/{table_token}/cart*`; `GET /menu/{table_token}/order`, `POST .../order/invoice-email`, `GET .../order-history`, `POST .../order`; `POST .../request-payment`, `POST .../call-waiter` into `back/app/public_menu_routes.py`. Shared tax/geo/price-guard helpers → `back/app/public_menu_helpers.py` (aliases remain in `main` for public order-modify).
- **Wired:** `app.include_router(public_menu_router)` (full `/menu/...` paths; OpenAPI tags unchanged / none).
- **Unchanged:** `/internal/validate-table/{token}`; staff menu token sign/verify + Redis `publish_order_update` / PIN helpers stay in `main` (lazy-imported from routes); public order-item modify (`DELETE/PUT /menu/.../order/{id}/items/...`, `DELETE .../order/{id}`) stays in `main` until slice 16.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_get_menu_dedup.py tests/test_public_menu_order_response.py tests/test_menu_order_history_scoping.py tests/test_menu_order_staff_inactive_table.py tests/test_menu_order_line_price_fallback.py tests/test_menu_stock_alert.py tests/test_table_cart.py tests/test_table_cart_api.py tests/test_public_tenant_menu.py -q` and `curl` `/api/health`; spot-check OpenAPI `/menu` paths.

## Twelfth slice (#635) - public tenants / resolve-host / public waiting-list

- **Moved:** `GET /public/tenants`, `GET /public/legal-urls`, `GET /public/resolve-host`, `GET /.well-known/satisfecho-domain-verification`, `GET /public/tenants/{tenant_ref}` (+ `/menu`), Satisfecho Delivery public create/config/status, reservation-agent + book-zones, `GET /public/table-lookup`, public guest-feedback + waiting-list create, staff `/tenant/guest-feedback*` into `back/app/public_tenant_routes.py`. Shared summary / legal URL / waiting-list helpers → `back/app/public_tenant_helpers.py` (aliases remain in `main` for tenant settings + staff waiting-list).
- **Wired:** `app.include_router(public_tenant_router)` (full `/public/...` and related paths; OpenAPI tags unchanged).
- **Unchanged:** staff menu token helpers, public delivery order token / guest-payment resolvers, `_tenant_stripe_crypto_configured`, and staff `/waiting-list*` CRUD stay in `main` (routes lazy-import where needed).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_public_tenants_list.py tests/test_public_tenant_whatsapp.py tests/test_public_tenant_menu.py tests/test_tenant_custom_domain.py tests/test_public_table_lookup.py tests/test_public_satisfecho_delivery.py tests/test_guest_feedback.py tests/test_waiting_list_seat_table.py tests/test_waiting_list_soft_delete.py tests/test_livekit_reservation_agent.py -q` and `curl` `/api/health`; spot-check OpenAPI `/public/tenants`, `/public/resolve-host`, waiting-list public paths. Note: `test_public_tenant_includes_google_review_url` expects no global legal URL fallback - clear `PUBLIC_APP_BASE_URL` when that env is set on the host.

## Thirteenth slice (#647) - tenant settings

- **Moved:** `GET/PUT /tenant/settings`, custom-domain verify, test-email / test-reservation-confirmation-email, clock-qr regenerate/token/disable, `/tenant/opening-hours/*`, `/tenant/kitchen-display-settings`, `/tenant/kitchen-stations*` (+ station defaults), `POST/DELETE /tenant/logo`, `POST/DELETE /tenant/header-background` into `back/app/tenant_settings_routes.py` (includes `_attach_platform_readiness_to_tenant_dict` and `_validate_weekly_opening_hours_json`).
- **Wired:** `app.include_router(tenant_settings_router)` (full `/tenant/...` paths; OpenAPI tags unchanged).
- **Unchanged:** product/provider image upload helpers (`_infer_content_type_from_filename`, `_resolve_raster_image_content_type`, `_delete_product_image_on_disk`, `optimize_image`) stay in `main`; `/tenant/onboarding-checklist`, `/tenant/activity-events`, `/tenant/order-payment-policy`, `/tenant/tse/dsfinvk-export` stay in `main` (other domains).
- **Verify:** `docker compose exec back python3 -m pytest tests/test_tenant_custom_domain.py tests/test_tenant_smtp_test_email.py tests/test_tenant_reservation_confirmation_test_email.py tests/test_tenant_logo_svg.py tests/test_public_layout.py tests/test_staff_home_mode.py tests/test_waiter_floor_recent_orders_limit.py tests/test_price_display_mode.py tests/test_default_tax_settings.py tests/test_get_menu_dedup.py tests/test_public_menu_order_response.py tests/test_public_tenant_menu.py -q` and `curl` `/api/health`; spot-check OpenAPI `/tenant/settings` paths. Explicitly re-check **public menu ordering** (prior break on #647).

## Fourteenth slice (#648) - auth / OTP / onboarding

- **Moved:** `POST /register` (+ verify-email / resend-verification / provider), `POST /onboarding/starter-products`, `GET /tenant/onboarding-checklist`, onboarding dismiss/undismiss, `GET /captcha/challenge`, `POST /token` (+ `/token/otp`), `POST /logout`, `POST /password-reset/request|confirm`, `POST /refresh`, `GET /ws-token`, `GET /users/me`, and `/users/me/otp/*` into `back/app/auth_routes.py` (helpers `_token_data_for_user`, login event/failure, password-reset resolve moved with the slice).
- **Wired:** `app.include_router(auth_router)` (full paths; OpenAPI tags unchanged).
- **Unchanged:** WebAuthn (`webauthn_routes.py`), customer-portal auth (`customer_routes.py`), staff work-session clock routes stay in `main`.
- **Verify:** `docker compose exec back python3 -m pytest tests/test_password_reset.py tests/test_refresh_token_rotation.py tests/test_login_captcha.py tests/test_login_events.py tests/test_otp_recovery_codes.py tests/test_otp_disable_password.py tests/test_require_staff_otp.py tests/test_owner_signup_verify.py tests/test_register_reserved_email_domains.py tests/test_onboarding.py tests/test_onboarding_checklist.py -q` and `curl` `/api/health`; spot-check OpenAPI `/token`, `/register`, `/users/me/otp` paths.

## Follow-ups

- Next ordered slice: reservations HTTP (#15). Open a GitHub follow-up issue when closing #648 for plan #15+ (see #623 partial-close gate if only docs/plan remain).
- Do not park for product preference: path prefixes and tags stay as today unless a human asks otherwise.
- Re-measure `wc -l back/app/main.py` after every few slices and refresh the inventory table above.
