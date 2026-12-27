# Kitchen display

**Status:** Shipped / current (reviewed 2026-07-26). Same component powers `/kitchen` and `/bar`.

The **kitchen display** is a dedicated full-screen view for the kitchen: large, readable order cards with auto-refresh and optional sound on new orders. Printed kitchen/bar tickets can use the classic or compact layout in **Settings → Printing**; KDS cards are unchanged (`docs/0070-hardware-printing.md`).

![Kitchen display - full-screen order cards](screenshots/kitchen.png)

## URL and access

- **URL:** `/kitchen` (e.g. `http://localhost:4202/kitchen`); bar route `/bar` uses the same component with a beverage/station filter.
- **Access:** Same as Orders - authenticated users with order access (owner, admin, kitchen, bartender, waiter, receptionist). Route protected by `authGuard` and `orderAccessGuard`.

## Waiter floor is not a second KDS

The Waiter floor (`/waiter`) shows a compact kitchen/bar/orders strip with ready / held / open-check / payment cues (tap a cue to select the table). **Prep work stays on fullscreen `/kitchen` and `/bar`** (mark ready, course fire, Call pickup). The floor strip does not replace those displays. Staff can open Kitchen or Bar from the strip header and from the Waiter floor overflow menu. See [`docs/0116-waiter-floor-design.md`](0116-waiter-floor-design.md).

## Features

- **Full-screen layout** - No sidebar; header with title, “Back to orders” link, sound toggle, fullscreen, timer settings, and last-refresh time.
- **Large order cards** - Order #, table name, customer (if any), **clear placed clock** (HH:MM plus relative age), live **Waiting** timer (mm:ss), list of items with quantity, name, notes, and item status (pending / preparing / ready / delivered).
- **Age / SLA visuals (#450 / #53)** - Each card uses a left-border color and progress bar from elapsed wait time: green → yellow → orange → red. An **SLA badge** shows Fresh / At risk / Overdue. Tenant thresholds default to 5 / 10 / 15 minutes and are editable via **Timer settings** (`GET`/`PUT /tenant/kitchen-display-settings`). Safe defaults apply when unset.
- **Category / product expected prep (#450 slice 3)** - Owners set expected prep minutes per category (and optional per-product override on Products). Timer settings choose:
  - **SLA mode:** `absolute` (overdue at ticket expected prep; yellow/orange from absolute minutes) or `percent_of_expected` (bands as % of expected).
  - **Multi-item aggregation** (default **max line**): also `sum` or `primary_category`.
  - When no expected prep is configured for a ticket’s lines, flat 5/10/15 absolute minutes still apply.
- **Priority / urgent** - Cards with `staff_urgent` sort first and show an Urgent badge. Users with `order:update_status` can mark or clear urgent on the kitchen/bar card (same API as `/orders`).
- **Read-only (order-level status)** - Order-level status still changes on `/orders`. Item status can be advanced on kitchen/bar when the user has `order:item_status`.
- **Active orders only** - Shows orders whose status is one of: `pending`, `preparing`, `ready`, `partially_delivered`, `paid` - and that still have at least one visible line in `pending` / `preparing` / `ready`. Not shown: `out_for_delivery`, `completed`, `cancelled` (and any other terminal statuses).
- **Auto-refresh** - Polling every 15 seconds plus live updates via WebSocket when order data changes. Waiting timer ticks every second.
- **Optional sound** - Toggle “Sound on” / “Sound off”. When on, a short double beep plays on WebSocket events `new_order` and `items_added`. Preference is stored in `localStorage` (`kitchen-display-sound`).

### Floor dish-ready alerts (#496 / #497)

When kitchen/bar (or any staff with `order:item_status`) marks a line **ready**, the backend also emits WebSocket `item_ready` (or `items_ready` for ticket-level ready). Floor roles hear a **distinct** sound on **any** staff route via `DishReadyAlertService` (not only `/orders`).

| Behaviour | Default |
|-----------|---------|
| Tenant enable | On (`dish_ready_alert_enabled`) |
| Sound preset | `chime` (`bell`, `double` also available) |
| Tablet vibrate | On when browser supports `Navigator.vibrate` (often unavailable on iOS) |
| Broadcast | Off (`dish_ready_alert_broadcast`) |
| Targeting (broadcast off) | Assigned waiter (table or floor default) + owner/admin. Unassigned table: managers only. |
| Targeting (broadcast on) | All floor roles: waiter, receptionist, owner, admin |
| Debounce | ~1.2s per order so multi-line ready does not spam |

Settings: **Settings → Kitchen stations** (dish-ready block). Per-device vibrate override is stored in `localStorage` (`dish-ready-vibrate`).

#### Kitchen / bar Call pickup (#497)

On `/kitchen` and `/bar`, when a card has ready lines, staff with `order:item_status` see **Call pickup**. Pressing it calls `POST /orders/{id}/pickup-notice`, which emits WebSocket `pickup_notice` and reuses the same sound + vibrate path and broadcast targeting. Distinct from **Mark urgent** (card sort) and guest call-waiter. Server cooldown ~20s; card shows **Notified** briefly.

### Course pacing hold / fire (#511)

Opt-in multi-course staging. Default **off** (`course_pacing_enabled` false) so existing tenants are unchanged.

| Piece | Behaviour |
|-------|-----------|
| Setting | Timer settings checkbox, or `PUT /tenant/kitchen-display-settings` with `course_pacing_enabled` |
| Product `course` | 1-9 (default 1). When pacing is on, course 2+ lines start **held** |
| KDS | Held lines show a Held badge + **Fire**; active pending/preparing lines get **Hold** |
| API | `PUT /orders/{id}/items/{item_id}/hold` and `.../fire` (`order:item_status`) |
| Status | Held lines cannot advance status until fired |

Details: [`docs/0112-course-pacing-hold-fire.md`](0112-course-pacing-hold-fire.md). Smoke: `npm run test:course-pacing`.

### Still open (follow-up)

- Finer station tags beyond current kitchen/bar routes are already partly covered by Settings → Kitchen stations; more station types remain optional.

## Satisfecho Delivery on kitchen / bar

Delivery channel orders appear on `/kitchen` and `/bar` like table orders, with these differences:

- **Table label** - API `table_name` is **`Satisfecho Delivery`** (no physical table; `table_id` is null). See [`docs/0053-satisfecho-delivery-order-channel.md`](0053-satisfecho-delivery-order-channel.md).
- **While prep is open** - Same active filter as above: cards stay until items leave pending/preparing/ready (or the order leaves the active set).
- **After courier pickup** - When the courier marks pickup, order status becomes **`out_for_delivery`**. Kitchen/bar **drop** that order (handoff done); courier track and staff Delivery / courier portal own the rest of the journey.

## Order and item comments (#284)

Optional free-text comments on line items and the whole order (GitHub **#284**). Stored in existing `OrderItem.notes` and `Order.notes`; trimmed and capped at **500** characters (`back/app/order_notes.py`). Comments never block checkout.

| Surface | Behaviour |
|---------|-----------|
| **Public menu** (table / take-away cart) | Per-line **Add comment** toggle + optional order-level notes textarea. Empty comments are omitted. |
| **Staff Orders** (`/orders`) | Same fields visible on order cards; staff can edit item notes (and delivery order notes) when editing an order. |
| **Kitchen / Bar** (`/kitchen`, `/bar`) | Item comments show as a highlighted amber block with a **Comment:** label (full text, no truncation). Order-level notes appear in a matching banner on the card. |
| **Kitchen / bar print tickets** | LAN-agent kitchen and bar jobs (classic and compact) print the trimmed item comment with customization and modifiers. See `docs/0070-hardware-printing.md`. |

Smoke: `npm run test:order-comments` from `front/` (see `docs/testing.md`). Unit helpers: `back/tests/test_order_notes.py`.

## Navigation

- Sidebar: link **“Kitchen display”** (same nav block as Orders). Opens `/kitchen`.
- From kitchen view: **“Back to orders”** returns to `/orders`.

## i18n

Translation keys under `KITCHEN_DISPLAY.*` and `NAV.KITCHEN_DISPLAY` in `front/public/i18n/` (en, de, es, ca).

## Prep stations (as many displays as you need)

You can run as many prep displays as the restaurant needs. Each product on an order is assigned to one station. That station shows only the lines it must prepare.

Examples:

- A **starters** station has its own display. It shows only starters.
- A **cocktails** station has its own display. It shows only drinks made at the bar.

When a guest or a waiter places an order, each station sees its own products. The rest of the order stays on the other displays.

Set this up under **Settings → Kitchen stations**. Map each product to a station, or use the tenant defaults for unmapped items (food vs beverages). Each order line then includes `kitchen_station_id`, `kitchen_station_name`, and `kitchen_station_route` (`kitchen` | `bar` | `none`).

### Ready-made / skip kitchen (#454)

Mark a product as **Ready-made (skip kitchen / bar)** on **Products**. Those lines:

- Resolve `kitchen_station_route` to **`none`** (never shown on `/kitchen` or `/bar`).
- Start as item status **`ready`** (no prep step).
- Are omitted from **kitchen** print jobs; they still appear on receipts and staff Orders.

Use for bottled drinks, packaged snacks, and other items that need no prep. Hybrid dine-in vs takeaway continues to use existing table / take-away / delivery channels (`order_channel`); this flag only controls KDS routing.

- **Kitchen display** (`/kitchen`) and **Bar display** (`/bar`) show a **Station** filter when at least one station exists for that route. **All stations** shows every line for that display. One station shows only the lines for that station.
- **Bookmark:** open `?station=<id>` for one station. Omit the parameter, or use `all`, to show every station on that display.
- **Printing:** Kitchen and receipt jobs can go to a LAN print agent via `POST /print-jobs` when an agent is online (`docs/0070-hardware-printing.md`). Otherwise browser and invoice print stay the same. A separate printed ticket per station is still a follow-up; see `docs/PRINTING.md`.

## Technical

- **Component:** `front/src/app/kitchen-display/kitchen-display.component.ts`
- **Route:** `app.routes.ts` - `/kitchen` with `authGuard` and `orderAccessGuard`
- **API:** `ApiService.getOrders(false)` and WebSocket `orderUpdates$`; `GET /tenant/kitchen-stations` for the filter; station CRUD and defaults under Settings (owner/admin).
- **Tests:** `front/src/app/kitchen-display/kitchen-display.component.spec.ts`; backend `back/tests/test_kitchen_stations.py` (resolution helpers).
