# This week in Satisfecho: Waiter floor service run, passkeys, and email invoice

Shipping since the last weekly digest (CHANGELOG 2.3.12 through 2.3.55) centered on the staff Waiter floor, optional passkeys, invoice email from the floor, and clearer public SEO.

## Waiter floor as a service hub

`/waiter` grew from a read-only status map into a day-of-service hub: live table status, in-place table detail, New order, edit lines and mark Delivered, Pay now with the shared payment dialog, and **Free now** after a paid check so the table returns to the floor without leaving the map.

Reservations and waitlist sit in the rail: upcoming bookings, add/notify/seat from the floor (Seat requires a table), phone and WhatsApp links, and soft-remove from the active queue. Kitchen and bar cues show table name and waiting age; takeaway ready orders get **Picked up**. Optional themes, pan/zoom memory, assign waiter, and an opt-in service-run checklist round out the floor. Tenants can set Waiter floor as staff home.

## Passkeys / WebAuthn

Owners can sign up and staff can sign in with platform authenticators (Touch ID, Face ID, Windows Hello). Password login stays available. Passkey manage lives under Account security; after verify or a password login with no credentials, soft prompts guide first-time passkey setup.

## Email invoice from Orders and Waiter

Staff can email invoice HTML from Orders and from Waiter table detail (tenant SMTP). On `/waiter`, Email invoice supports billing-customer search, order-email chips, or a guest form that links a BillingCustomer before send.

## Kitchen course pacing and floor décor

Opt-in KDS course pacing can hold later courses until staff fire them (products support serving course 1-9). Owners can place walls and plants on the Tables canvas; Waiter floor shows them read-only for orientation. Soft snap on the canvas eases layout without locking free placement.

## Discoverability and account safety

Marketing routes gained locale URLs, prerendered HTML for crawlers, and stronger news/sitemap wiring. Signup rejects reserved/example email domains. Purchase-order and inventory paths keep supplier data tenant-scoped; the related public security advisory documents the patched release.

## Also shipped in the same window

- Settings search by keyword (sections and common fields)
- Reports Quick Range presets (Yesterday, quarters, YTD, year)
- Shared staff POS header across Orders / Waiter / Tables
- Compact shell-wide staff toasts for success and error feedback

All of the above is drawn from real CHANGELOG entries - no filler, no customer names.
