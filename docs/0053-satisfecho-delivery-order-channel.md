# Satisfecho Delivery order channel (first-party)

Staff can mark orders as **Satisfecho Delivery** (own channel, not Glovo/Uber). Staff UI on `/staff/orders` can create these orders, filter the **Delivery** tab, and update address/courier. Guests can place delivery orders on the public checkout at `/delivery/{tenantId}` (menu → cart → address → pay).

## Order fields

| Field | Meaning |
|-------|---------|
| `order_channel` | `table` (default), `satisfecho_delivery`, or `marketplace` |
| `delivery_address` | Drop-off address (nullable; required for Satisfecho create) |
| `customer_phone` | E.164 phone (nullable; **required** on public create) |
| `courier_user_id` | Optional FK to a `courier` user on the same tenant |
| `delivery_latitude` / `delivery_longitude` | Optional drop-off coords for staff/courier maps (#593); not on public track |
| `notes` | Reused as delivery notes (courier `delivery_notes`) |

Marketplace orders still use `delivery_integration_id` / `external_order_ref`; create path sets `order_channel=marketplace`. Satisfecho Delivery does **not** set `delivery_integration_id`; `table_id` is null.

## API

- `POST /orders/satisfecho-delivery` - staff (`order:update_status`): create with items + address (+ optional phone/name/notes/courier). Kitchen is notified immediately.
- `POST /public/tenants/{tenant_id}/satisfecho-delivery` - **public** (rate-limited): create with items + **required** address and phone (+ optional name/notes). No courier assign. Returns `public_order_token`, `total_cents`, and payment hints (`stripe_publishable_key`, `revolut_configured`). Kitchen/inventory notify is deferred until payment succeeds. Public creates set `session_id=public_satisfecho_delivery` so ops can TTL-clean abandoned unpaid rows (see below). When a **verified** end-user `customer_access_token` cookie is sent (`withCredentials` on the SPA), the new order sets `customer_id` so it appears under `GET /customer/orders` (#585); guests and unverified accounts stay unlinked.
- **Item `product_id` (#304):** On both staff and public Satisfecho Delivery create, each line `product_id` may be a tenant-scoped public-menu **`TenantProduct.id`** (resolved to the linked `Product` via `_resolve_product_lines` in `delivery_order_service`) or a legacy **`Product.id`**. Cross-tenant IDs must not resolve. Regression: `back/tests/test_public_satisfecho_delivery.py::test_public_create_accepts_tenant_product_menu_ids`; UI smoke: `npm run test:delivery-checkout` (see `docs/testing.md`).
- `PUT /orders/{id}/delivery` - update delivery metadata on Satisfecho Delivery orders only.
- `GET /orders` - includes `order_channel`, `delivery_address`, `customer_phone`, `courier_user_id`; `table_name` is `"Satisfecho Delivery"` for that channel.
- `GET /users/couriers` - staff (`order:read`): list courier-role users for assign UI.
- `GET /courier/orders` / `GET /courier/orders/{id}` - lists marketplace **and** Satisfecho Delivery; list rows include `courier_user_id`, `delivery_address`, `customer_phone`, and `total_cents` so the courier **Mine** tab can show staff-assigned deliveries; detail returns the same address/phone fields plus `allowed_actions`.
- `POST /courier/orders/{id}/actions` - courier fulfillment mutations (`accept` | `reject` | `picked_up` | `delivered`). See **Courier status actions** below.

### Guest payment (table or public delivery)

Stripe/Revolut guest endpoints accept **exactly one** of:

- `table_token` - existing table / take-away menu checkout, or
- `public_order_token` - public Satisfecho Delivery checkout (signed, ~1h).

Endpoints: `POST /orders/{id}/create-payment-intent`, `confirm-payment`, `create-revolut-order`, `confirm-revolut-payment`.

Revolut success redirect for delivery: `{PUBLIC_APP_BASE_URL}/delivery/{tenantId}/payment-success?order_id=…&public_order_token=…`.

## Public UI

- `/delivery/:tenantId` - cart + address (+ postal code / location when configured) + Stripe/Revolut pay; shows delivery fee before pay. Cart lines post the public-menu catalog id (`TenantProduct.id`); create accepts that id or legacy `Product.id` (see **Item `product_id`** under API).
- On the **menu** step only, a fixed bottom bar shows item count, total, and a compact **View cart** CTA (not full-bleed; see #360 / #620). Cart and address steps use inline actions so the bar does not cover them.
- `/delivery/:tenantId/payment-success` - confirms Revolut after redirect; links to track page.
- `/delivery/:tenantId/track?order_id=&public_order_token=` - customer live status (polling; no maps).
- `/public-menu/:tenantId` - read-only menu with a link to delivery checkout.

## Delivery fee and coverage (tenant settings)

Staff configure under **Settings → Payments → Satisfecho Delivery** (also via `PUT /tenant/settings`):

| Field | Meaning |
|-------|---------|
| `delivery_fee_cents` | Flat fee added to public (and staff) Satisfecho Delivery create totals / payment intents (default `0`) |
| `delivery_postal_codes` | Optional JSON array of allowed postal codes; when set, public create requires a matching `postal_code` |
| `delivery_radius_meters` | Optional max distance from tenant `latitude`/`longitude`; when set with coords, public create requires `delivery_latitude`/`delivery_longitude` |
| `delivery_auto_assign_enabled` | When `true`, auto-assign a courier if none is set on staff create or after public pay (`publish_satisfecho_delivery_order`). Default `false`. Rule: least open assigned delivery load, then lowest user id. Staff **Edit delivery** courier dropdown always overrides. |

`Order.delivery_fee_cents` stores the fee snapshot at create time. Guest payment amounts = line items + that fee.

### Maps (#593)

Staff (`/staff/orders` edit delivery) and courier (`/courier/orders/{id}`) show an **OpenStreetMap** embed when restaurant and/or drop-off coordinates exist. No paid map API key; provider is OSM embed only. Public `/delivery/.../track` stays coarse status polling without maps or extra PII.

Public helpers:

- `GET /public/tenants/{tenant_id}/satisfecho-delivery-config` - fee + coverage hints (no secrets).
- `GET /public/orders/{order_id}/delivery-status?public_order_token=` - coarse status for the track page.

Customer track statuses: `awaiting_payment` → `received` → `preparing` → `out_for_delivery` → `delivered` (also `cancelled`). Derived from pay state, item statuses, and courier `out_for_delivery` / completed - not a 1:1 map of raw `order.status` after online pay.

`public_order_token` lifetime is **24 hours** (covers pay + track). Unpaid public checkout TTL cleanup remains **2 hours**.

Maps UI (staff/courier OSM embed) and automatic courier matching (`delivery_auto_assign_enabled`) shipped in [#593](https://github.com/satisfecho/pos/issues/593). Aggregator Uber Eats is [#587](https://github.com/satisfecho/pos/issues/587).

## Courier status actions

Courier-only; tenant-scoped. Mutations require the order to be a delivery order (marketplace or Satisfecho Delivery). Responses return the updated courier order detail (including `allowed_actions`).

| Action | Who | Preconditions | Effect |
|--------|-----|---------------|--------|
| `accept` | Any courier on the tenant | Open status; `courier_user_id` is null | Sets `courier_user_id` to the current courier (claim from **Available**) |
| `reject` | Assigned courier | Open status, assigned to self, **not** `out_for_delivery` | Clears `courier_user_id` (back to **Available**) |
| `picked_up` | Assigned courier | Effective status is `ready` | Sets order status to `out_for_delivery` (items stay `ready`) |
| `delivered` | Assigned courier | Status is `ready` or `out_for_delivery` | Marks all active items `delivered` (with `delivered_by_user_id`); order becomes `completed` |

Terminal statuses (`paid`, `completed`, `cancelled`) allow no courier actions. Couriers cannot act on orders assigned to another courier.

Kitchen semantics: item-level statuses remain the source of truth for pending → preparing → ready → delivered. `out_for_delivery` is an order-level courier-in-transit marker that does not remap item statuses until `delivered`.

## Staff UI

- `/staff/orders`: **New delivery order**, **Delivery** filter tab (Satisfecho + marketplace, with channel badges), **Edit delivery** for address/phone/name/notes/courier.
- `/waiter` **Picked up** (#554) is for **Take away / counter** tables only (`PUT /orders/{id}/status` → `completed`). It does **not** run courier `picked_up` → `out_for_delivery`; that stays on `/courier` for `satisfecho_delivery` / marketplace.

## Unpaid public checkout cleanup (TTL)

Guests who abandon checkout leave **pending unpaid** public Satisfecho Delivery orders (kitchen never notified). Cleanup is idempotent and **does not** touch staff-created Satisfecho Delivery orders.

| Rule | Value |
|------|--------|
| Marker | `session_id = public_satisfecho_delivery` (set only when `notify_kitchen=False`) |
| Eligible | channel `satisfecho_delivery`, status `pending`, no `payment_method` / `paid_at`, not soft-deleted, `created_at` older than TTL |
| Default TTL | **2 hours** (past `public_order_token` ~1h lifetime; override with `--ttl-hours`) |
| Effect | Cancel order + items (`cancelled_by=ttl_cleanup`), set `deleted_at` (excluded from Informes). No kitchen WS / inventory (never published). |

```bash
# All tenants
docker compose exec back python -m app.seeds.cleanup_unpaid_public_delivery
docker compose exec back python -m app.seeds.cleanup_unpaid_public_delivery --dry-run
docker compose exec back python -m app.seeds.cleanup_unpaid_public_delivery --ttl-hours 4 --tenant-id 1
```

Optional ops: schedule on amvara9 host cron via `./scripts/cleanup-unpaid-public-delivery-on-server.sh` (hourly UTC). Install steps and copy-paste crontab: **`docs/0001-ci-cd-amvara9.md`** § Unpaid public Satisfecho Delivery cleanup. Separate from tenant-1 demo reset - demo reset already wipes tenant 1 orders, so it does not need this hook.

Tests: `back/tests/test_cleanup_unpaid_public_delivery.py`.

## Demo seed (tenant 1)

`seed_demo_courier_user` (also run by `reset_demo_data` / `bootstrap_demo` before orders) ensures tenant 1 has one courier-role user when missing. Defaults: `COURIER_EMAIL=courier-test-phase1@amvara.de` / `COURIER_PASSWORD=secret` (same as `front/scripts/test-courier-actions.mjs`). Idempotent; does not create couriers on other tenants.

`seed_demo_orders` (also run by `reset_demo_data`) includes a small mix of Satisfecho Delivery samples (`order_channel=satisfecho_delivery`, `table_id` null, address/phone) so the Delivery tab, kitchen cards, and courier Mine list stay populated after daily demo reset. If tenant 1 already has table orders but no Delivery rows, it adds the Delivery mix without wiping table orders. Assigns `courier_user_id` when a courier exists (after the courier seed above).

`seed_demo_delivery_settings` (also run by `reset_demo_data` / `bootstrap_demo`) sets tenant 1 `delivery_fee_cents=250` and postal codes `28001` / `28013` when fee and zone are still unset, so public `/delivery/1` shows a fee and rejects out-of-zone codes. Idempotent; does not overwrite operator-customized fee/zone. Check: `python -m app.seeds.check_demo_delivery_settings`.

## Migration

`back/migrations/20260720220000_order_satisfecho_delivery.sql` - columns + backfill marketplace channel from existing `delivery_integration_id`.

`back/migrations/20260721220000_order_status_out_for_delivery.sql` - adds `out_for_delivery` to the `orderstatus` enum.

`back/migrations/20260723220000_delivery_zones_fees.sql` - tenant `delivery_fee_cents` / `delivery_radius_meters` / `delivery_postal_codes`; order `delivery_fee_cents` snapshot.
