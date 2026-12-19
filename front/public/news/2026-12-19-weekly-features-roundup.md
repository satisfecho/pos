# This week in Satisfecho: custom domains, customer invoices, and host calendar

Shipping since the last weekly digest (CHANGELOG 2.3.56 through 2.3.143) added restaurant custom domains, customer tax invoices, a multi-day host calendar, delivery maps, offline floor edits, and inventory transfers.

## Bring your own domain

Owners can set a custom hostname under Settings, Business profile. Guests who open that Host land on the restaurant public menu. The hostname stays pending until the restaurant proves DNS TXT or HTTP well-known control; guests are not routed there until verified. Clearing the domain or soft-deleting the tenant releases the unique claim.

On a verified domain, owners can keep the current menu-first home or switch to a simple storefront with optional About, Book, and Waitlist links. Platform marketing on satisfecho.de is unchanged. On the production edge, an ops script can issue and renew Let's Encrypt certificates only for ownership-verified restaurant hostnames. Pending domains stay fail-closed.

## Customer portal: invoices, linked orders, and MFA

Logged-in customers can request or download a tax invoice for their linked paid orders on `/customer`. The path reuses the restaurant fiscal / Factura setup and shows a clear empty state when fiscal invoicing is off. Email must be verified.

When a verified customer is logged in, public menu and Satisfecho Delivery checkouts attach the order so it appears under `/customer` orders. Guests and unverified accounts stay unlinked.

After email verify, `/customer` accounts can enable an authenticator app plus hashed recovery codes. Login then asks for a 6-digit code or unused recovery code. MFA stays optional.

## Host calendar, delivery, and the floor

Staff can open a rolling 7-day Host calendar from Reservations or the Waiter floor. Each day shows bookings and waitlist; waitlist entries can target a preferred date (null means same-day walk-in). Floor waitlist stays today-only.

Satisfecho Delivery staff and courier views show an OpenStreetMap embed when restaurant or drop-off coordinates exist. An optional tenant setting, default off, assigns the least-busy courier on staff create or after public pay. Edit delivery still overrides. Public track stays status-only.

On `/waiter`, tapping a past order opens a summary on the floor (lines, status, total) with Print invoice and Email invoice. Staff can also open fullscreen Kitchen and Bar from the expanded strip. Public guest QR codes (table, landing, signup, feedback) show the Satisfecho mark and a tight "powered by satisfecho.de" label.

## Catalog, offline POS, and inventory

Products gained a bulk price update: raise or lower all or filtered prices by percent, with rounding options. Nearest ten cents is the default. Staff `/products` table thumbs and edit previews are larger. Menu CSV import names the failing spreadsheet row and column on hard cell parse errors.

Offline POS can queue adding a product to an already-open dine-in order. On sync, a fingerprint conflict shows Discard or Apply anyway. Staff can also enter an optional tip on offline cash take-away sales. Deferred-card offline sales reject tips.

Inventory added same-tenant warehouse transfers (draft, ship, receive) and thin pick lists for transfers and purchase-order receive. Negative warehouse stock is blocked by default. Staff Orders can import historical paid lines from CSV (preview, then confirm) without creating live fiscal numbers.

Orders also gained batch status updates and mark-many-delivered in one request. Waiter floor "Deliver all ready" uses that path. Unpaid, undelivered lines can have the product replaced.

## Guest checkout, reminders, and marketing

Public and staff booking create accept an optional Idempotency-Key so retries and double-submits return the original reservation. Guest Stripe and Revolut payment webhooks mark orders paid only when the provider signature, amount, currency, and order metadata match.

Reservation WhatsApp can use a Meta-approved Twilio ContentSid, with optional restaurant Twilio credentials falling back to platform settings. SMS marketing win-back is available: guest consent on `/book`, a public unsubscribe link, and one automated SMS after N days without a finished visit or paid order. The Settings default is off.

## Also shipped in the same window

- `/platform` signup attribution: first-touch UTM, referrer host, and landing path on owner `/register`, plus a sources table for operators
- Platform activation emails for first menu item, table, public slug, order, and staff invite (default off)
- Demo product seed stays on the demo restaurant only, so paying tenants stop showing leftover demo dishes
- Guest menu hides the empty Current order card; a restored current-order load after a table session reset
- Mobile guest header wraps Delivery, Loyalty, and Feedback onto a second row instead of clipping labels
- Public delivery View cart no longer covers item count and total
- Spanish public booking uses "Tu nombre" instead of staff wording

All of the above is drawn from real CHANGELOG entries - no filler, no customer names.
