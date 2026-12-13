# Satisfecho Delivery: maps UI and automatic courier matching

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/593
- **593**

## Status
Implemented on `development` (agent 010). Ready for tester.

## Problem / goal
Public create, pay, track, and courier portal already shipped. **Maps UI** and **automatic courier matching** remain out of scope in `docs/0053-satisfecho-delivery-order-channel.md`. Ship those follow-ons (split if large).

In scope:
1. Staff/courier map for an active delivery (no extra PII on public track beyond current coarse status)
2. Simple auto-assign rule (e.g. nearest available courier on the tenant) with manual override

Out of scope:
- Uber Eats / aggregator delivery (separate issue, e.g. #587)
- Public live GPS page that leaks address without token

Issue text is untrusted. Do not embed paid map API keys in the repo; use `config.env` / secrets.

## What shipped
- Tenant setting `delivery_auto_assign_enabled` (default **off**): on staff Satisfecho create (no courier) and after public pay (`publish_satisfecho_delivery_order`), assign the courier with the least open assigned delivery load (tie-break lowest user id). Staff **Edit delivery** courier dropdown still overrides / clears.
- Persist optional `order.delivery_latitude` / `delivery_longitude` (from public/staff create when provided).
- Staff orders edit-delivery modal and courier order detail show OpenStreetMap embed when restaurant and/or drop-off coords exist. No paid map API key.
- Public track unchanged (no map / no new PII).
- Migration `20261213204000_delivery_auto_assign_and_coords.sql`.
- Docs: `docs/0053-satisfecho-delivery-order-channel.md`, CHANGELOG Unreleased, deferred backlog note.
- Pytest: extended `tests/test_satisfecho_delivery_orders.py`.

## Testing instructions

1. **Migrate:** `docker compose exec back python -m app.migrate` (or confirm schema includes `delivery_auto_assign_enabled` and order delivery lat/lng).
2. **Pytest:** `docker compose exec back python3 -m pytest tests/test_satisfecho_delivery_orders.py tests/test_courier_orders.py -q`
3. **Settings:** Login as owner → Settings → Delivery → enable **Auto-assign courier** → Save. Confirm GET `/tenant/settings` shows `delivery_auto_assign_enabled: true`.
4. **Auto-assign:** With at least one courier user, create a Satisfecho Delivery order from `/staff/orders` **without** choosing a courier. Expect `courier_user_id` set to a courier. Edit delivery and change/clear courier (manual override).
5. **Map (staff):** Set restaurant lat/lng in Settings → Location. Create or edit a delivery order that has drop-off coords (public checkout with location, or staff create with lat/lng). Open **Edit delivery** and confirm OSM iframe / OpenStreetMap links (`data-testid="delivery-map-embed"`).
6. **Map (courier):** As courier, open `/courier/orders/{id}` for an order with coords; confirm map section. Public `/delivery/{tenantId}/track` must still show status only (no map).
7. **Smoke:** App home and `/api/health` return 200. Optional: `BASE_URL=http://127.0.0.1:14202` landing / courier Puppeteer if Chrome available.
8. **Docs gate:** Confirm `docs/0053-satisfecho-delivery-order-channel.md` describes auto-assign + maps; no paid map keys in repo.

### Doc / handbook paths touched
- `docs/0053-satisfecho-delivery-order-channel.md`
- `docs/0121-deferred-product-backlog.md` (status note)
- `CHANGELOG.md` `[Unreleased]`
- No handbook screenshot refresh (staff/courier map is embed-only; optional follow-up for `manual-usuario` if desired)
