---
## Closing summary (TOP)

- **What happened:** Tester verified PASS for Satisfecho Delivery maps UI and automatic courier matching (#593).
- **What was done:** Shipped optional auto-assign (least-load courier), delivery lat/lng persistence, and OSM embeds on staff Edit delivery and courier order detail; public track stayed status-only; docs and pytest updated.
- **What was tested:** Schema/migrate, 19 pytest, settings toggle, auto-assign + manual override, staff/courier OSM embeds, public track no map, smoke home/health, docs gate - all PASS.
- **Why closed:** All acceptance criteria passed; ready to archive.
- **Closed at (UTC):** 2026-12-14 00:39
---

# Satisfecho Delivery: maps UI and automatic courier matching

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/593
- **593**

## Status
Verified PASS by tester (agent 020). 2026-12-14T00:34:58Z–00:38:43Z UTC.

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

## Test report

1. **Date/time (UTC):** start 2026-12-14T00:34:58Z, end ~2026-12-14T00:38:43Z. Log window: last ~25m on `pos-back` / `pos-front`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (+ amvara3 overlay already running). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced via `./scripts/git-sync-development.sh`).
3. **What was tested:** Migration/schema for auto-assign + delivery coords; pytest delivery/courier; Settings auto-assign toggle + GET `/tenant/settings`; staff create without courier auto-assigns + manual clear/reassign; staff Edit delivery OSM embed; courier order detail OSM embed; public track status-only (no map); smoke home/health; docs gate / no paid map keys.
4. **Results:**
   - Migrate / schema (`delivery_auto_assign_enabled`, `order.delivery_latitude`/`delivery_longitude`, migration `20261213204000_…` applied): **PASS** - migrate up to date; columns present in DB.
   - Pytest `tests/test_satisfecho_delivery_orders.py` + `tests/test_courier_orders.py`: **PASS** - 19 passed.
   - Settings enable Auto-assign + GET `/tenant/settings`: **PASS** - PUT then GET `delivery_auto_assign_enabled: true`; UI checkbox `#delivery_auto_assign_enabled` present and checked.
   - Auto-assign on staff create without courier + manual override: **PASS** - POST `/orders/satisfecho-delivery` order 1061 got `courier_user_id=1`; PUT delivery cleared to null then reassigned to 1.
   - Map (staff) OSM embed: **PASS** - Puppeteer Edit delivery on order 1061 showed `[data-testid=delivery-map-embed]` iframe `openstreetmap.org/export/embed.html`.
   - Map (courier) + public track no map: **PASS** - `/courier/orders/1061` embed present; `/delivery/1/track` for public order 1062 showed `[data-testid=delivery-track-status]` and no map embed/OSM iframe.
   - Smoke home + `/api/health`: **PASS** - both HTTP 200 (`{"status":"ok"}`).
   - Docs gate / no paid map keys: **PASS** - `docs/0053` documents auto-assign + OSM; `docs/0121` marks #593 shipped; no Mapbox/Google Maps API keys in `config.env.example`.
   - Contrast: **PASS (N/A for new palette)** - map uses existing surface/border/primary tokens around OSM iframe; no tenant wash colour change in scope.
5. **Overall:** **PASS**
6. **Product owner feedback:** Auto-assign is easy to enable and staff can still override the courier. Staff and courier maps are clear enough with OSM embeds and do not push map data onto the public track page. Ready for closer archive; no handbook screenshot required per task notes.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/api/health
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/settings
   5. http://127.0.0.1:14202/staff/orders
   6. http://127.0.0.1:14202/courier/login
   7. http://127.0.0.1:14202/courier/orders/1061
   8. http://127.0.0.1:14202/delivery/1/track?order_id=1062&public_order_token=(redacted)
8. **Relevant log excerpts:** No TS/NG front build errors in the window. Back access log shows successful `POST /token` during UI checks; no unfiltered 500/traceback noise tied to this feature. Pytest: `19 passed in 9.87s`.
