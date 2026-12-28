# Table PIN Security System

## Status: shipped

Table PIN security is **live**. Prefer this status section (and current code) over treating the rest of the doc as an open design proposal.

**What shipped**

- **Staff:** activate table → 4-digit PIN, regenerate PIN, close/deactivate (`POST /tables/{id}/activate`, `…/regenerate-pin`, `…/close`).
- **Public menu:** inactive tables reject orders (“not accepting orders”); PIN required on place-order and on guest quantity, line-remove, and cancel; PIN kept in `sessionStorage` for the table session.
- **Shared order:** one active order per activated table; customers append to the same order.
- **Shared draft cart (#349):** activated dine-in tables sync pre-submit cart lines via Redis (`/menu/{token}/cart`) and WebSocket `cart_updated`. Each device keeps its own `session_id` for attribution; Place Order submits **only that device’s** lines. Take-away tables stay local-only. Cart clears on table close.

**Optional GPS / location check**

- Tenant fields `latitude` / `longitude` / `location_radius_meters` / `location_check_enabled` (default **off**) and Settings UI exist.
- When enabled, public `POST /menu/{table_token}/order` may flag (not block) orders outside the radius via `flagged_for_review` / `location_flagged` - **not** a missing epic; leave off unless the restaurant opts in.
- Do **not** start a new GPS product track from this doc.

Anything below is **operator / reference** detail (workflows, schema, API shapes, troubleshooting).

---

This document describes the table PIN security system implemented to prevent unauthorized ordering through shared or bookmarked menu links.

## Overview

The Table PIN Security System provides a multi-layered approach to ensure that only customers physically present at a table can place orders:

1. **Table Activation** - Staff must activate a table before customers can order
2. **PIN Validation** - Customers enter a 4-digit PIN to place orders
3. **Shared Orders** - One order per table (all customers add to the same order)
4. **Location Verification** (Optional) - GPS-based flagging for suspicious orders (off by default; see Status)

## How It Works

### Staff Workflow

1. **Activate Table**
   - When customers arrive, staff clicks "Activate" on the table card
   - System generates a random 4-digit PIN (e.g., "4829")
   - An empty order is created for the table
   - PIN is prominently displayed for staff to share with customers

2. **Share PIN**
   - Staff verbally tells customers the PIN
   - PIN is displayed on the table card in the admin panel

3. **Regenerate PIN** (if needed)
   - If staff suspects PIN was shared externally, click "New PIN"
   - Generates a fresh PIN without closing the table
   - Old PIN immediately becomes invalid

4. **Close Table**
   - When customers leave, staff clicks "Close Table"
   - Clears the PIN and active order link
   - Table returns to inactive state

### Customer Workflow

1. **Scan QR Code**
   - Customer scans the permanent QR code on the table (staff QR cards also show a large table label and the public platform host for print/display; the QR payload remains the full `/menu/{token}` URL)
   - Menu loads with all products visible
   - Browse and add items to cart freely
   - Public `GET /public/table-lookup` may confirm a token the guest already has (QR / pasted menu link). A printed table name returns only non-secret hints and **does not** return the menu capability token (#653). The landing demo **Try demo: Take Away** uses `GET /public/demo-table` (tenant 1 Take Away only; prefers an active Take Away row when more than one exists).

2. **Place Order**
   - When ready to order, tap "Place Order"
   - PIN modal appears asking for the 4-digit code
   - Enter PIN provided by staff

3. **PIN Validation**
   - If correct: Order is submitted, PIN stored in browser session
   - If incorrect: Error message, can retry
   - Subsequent orders during session don't need PIN re-entry

4. **Shared Order**
   - All customers at the table see the same placed order
   - Items added by anyone appear for everyone after Place Order
   - Staff can see the complete table order
   - **Shared draft cart (#349):** before Place Order, activated dine-in tables also share cart lines (name attribution per `session_id`). Place Order still requires PIN and only submits the current device’s lines.

## Security Layers

### Layer 1: Table Activation
- Tables are inactive by default
- Inactive tables reject all order attempts
- Only staff can activate/deactivate tables

### Layer 2: PIN Validation
- 4-digit numeric PIN required for every dine-in place-order and for guest quantity change, line remove, and cancel
- Take-away / home-ordering tables and a valid staff menu `staff_access` token skip the PIN, matching place-order
- PIN is per-table, changes each activation
- Stored in `sessionStorage` (cleared when browser closes)
- Guest mutations also require a matching `session_id` when `Order.session_id` is set. Shared dine-in orders leave `Order.session_id` unset, so the PIN is the guest proof for those changes
- Guests cannot quantity-change, remove a line, or cancel once the order is paid or completed (`paid_at` or paid/completed status). Staff corrections stay on the staff order APIs

### Layer 3: Shared Order Model
- One order per active table session
- Remote orders would be instantly visible to customers at the table
- Makes malicious orders immediately detectable

### Layer 4: Location Verification (Optional)
- Restaurant sets their GPS coordinates in Settings
- When customers order, browser requests location permission
- Orders from outside the radius are flagged (not blocked)
- Staff can review flagged orders

## Database Schema

### Table Model
```
order_pin: VARCHAR(6)        -- 4-digit PIN
is_active: BOOLEAN           -- Is table accepting orders?
active_order_id: INTEGER     -- Current shared order FK
activated_at: TIMESTAMP      -- When activated (staff Tables UI shows live duration + start time while is_active)
```

### Tenant Model (Location Settings)
```
latitude: DOUBLE PRECISION   -- Restaurant GPS latitude
longitude: DOUBLE PRECISION  -- Restaurant GPS longitude
location_radius_meters: INT  -- Validation radius (default: 100m)
location_check_enabled: BOOL -- Enable GPS checking
```

### Order Model
```
flagged_for_review: BOOLEAN  -- Needs staff attention
flag_reason: VARCHAR         -- Why order was flagged
```

### OrderItem Model
```
added_by_session: VARCHAR    -- Which browser added this item
location_flagged: BOOLEAN    -- Added from suspicious location
```

## API Endpoints

### Table Session Management

```
POST /tables/{id}/activate
Response: { id, name, pin, is_active, active_order_id, activated_at }

POST /tables/{id}/close
Response: { id, name, is_active, message }

POST /tables/{id}/regenerate-pin
Response: { id, name, pin, is_active }

GET /tables/with-status
Includes activated_at (ISO) so floor UI can show how long the table has been Active.
```

### Order Submission

```
POST /menu/{table_token}/order
Request: {
  items: [...],
  pin: "1234",           # Required
  latitude: 41.385064,   # Optional
  longitude: 2.173404    # Optional
}
Response: { order_id, items_added }

Error Responses:
- 403: "Table is not accepting orders"
- 403: "PIN required"
- 403: "Invalid PIN"
```

### Guest order changes

```
PUT /menu/{table_token}/order/{order_id}/items/{item_id}?session_id=...&pin=...
DELETE /menu/{table_token}/order/{order_id}/items/{item_id}?session_id=...&pin=...
DELETE /menu/{table_token}/order/{order_id}?session_id=...&pin=...
```

Dine-in guests send the same PIN used at place-order (and `staff_access` when the menu was opened from a staff link). Paid or completed orders return 400. Items already preparing, ready, or delivered stay blocked.

### Menu Response

The `GET /menu/{table_token}` endpoint now includes:
```json
{
  "table_is_active": true,
  "table_requires_pin": true,
  "active_order_id": 123,
  ...
}
```

## Configuration

### Enable Location Verification

1. Go to **Settings** → **Payment Settings**
2. Enable "Location verification"
3. Enter your restaurant's coordinates OR click "Use current location"
4. Set the radius in meters (default: 100m)
5. Save changes

### Recommended Settings

| Setting | Recommended Value | Notes |
|---------|-------------------|-------|
| Radius | 50-100 meters | Small radius for precision |
| Location Check | Enabled | Flags but doesn't block |

## Frontend Components

### Tables Component
- Status badge (Active/Inactive with animated dot)
- PIN display (large, readable font)
- Activate/Close/New PIN buttons
- Disabled state while loading

### Menu Component
- PIN modal (4-digit input, numeric keyboard on mobile)
- Error handling for invalid PIN
- PIN stored in `sessionStorage` per table
- Geolocation request (non-blocking)

### Settings Component
- Location verification toggle
- Latitude/Longitude inputs
- Radius configuration
- "Use current location" button

## Translations

All UI strings are translated in:
- English (en)
- Spanish (es)
- Catalan (ca)
- German (de)
- Hindi (hi)
- Chinese Simplified (zh-CN)

## Migration

Apply the database migration:

```bash
docker-compose exec backend python -m app.migrate
```

Or run manually:
```sql
-- See: back/migrations/20260204000000_add_table_pin_and_location.sql
```

## Troubleshooting

### "Table is not accepting orders"
- Staff needs to click "Activate" on the table
- Check if table was accidentally closed

### "Invalid PIN"
- Verify the correct PIN with staff
- Staff may have regenerated the PIN
- Check for typos (common: 0/O, 1/I)

### Location flagged orders
- Orders from outside radius are flagged, not blocked
- Customer may have denied location permission
- GPS accuracy varies (especially indoors)

### PIN not being asked
- PIN is stored in `sessionStorage` after first success
- Clear browser data or use incognito to test
- Different browsers/devices each need their own PIN entry

## Security Considerations

1. **PIN Complexity**: 4-digit PINs (10,000 combinations) are sufficient for short-lived table sessions
2. **Rate Limiting**: Consider adding rate limiting for PIN attempts in production
3. **Expiration**: PINs are cleared when table is closed (natural expiration)
4. **Visibility**: PIN is only visible to authenticated staff in admin panel
5. **Location**: GPS verification is optional and flags (doesn't block) orders
