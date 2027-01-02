# This week in Satisfecho: compact kitchen tickets, MCP setup, and buyer guides

Shipping since the last weekly digest (CHANGELOG 2.3.155 through 2.3.174) added a compact kitchen slip layout, a public MCP / Agents page, and crawlable use-case and buyer-guide pages.

## Compact kitchen tickets and line comments

Settings, Printing can switch kitchen and bar slips from the classic long header to a short layout: station, time, table or order type, items, and a short order number. Classic stays the default. Guest bills, Factura, and receipts are unchanged. Thermal compact slips need print agent 1.4.0.

LAN-agent kitchen and bar slips now include the trimmed line comment together with customization and modifiers. Receipts and guest bills stay on customization and modifiers only.

## Public MCP / Agents page

Visitors can find optional tenant MCP keys on the features list and `/features/mcp-agents`, then follow setup steps in the user manual. MCP stays default off and requires a restaurant-issued key.

## Use-case and buyer-guide pages

The homepage, features, pricing, about, and footer now link to open-source self-host, hosted vs self-host pricing, QR menu and table ordering, and the kitchen display. Titles and crawler notes use those same phrases. Offline copy stays limited to short staff outages.

The homepage and `/features` also link to crawlable pages for cafe POS, full-service restaurant POS, food truck POS, and multi-location restaurant groups. Each page says what the product does, who it is for, and how to start.

The homepage, `/features`, and `/pricing` link to guides on when to self-host, what a free restaurant POS includes, short-outage staff queue vs cloud, and AGPLv3 self-hosting. Copy stays factual and does not name other products.

Homepage, features, pricing, about, feature-detail, use-case, and buyer-guide strings from that slice now appear in Catalan, French, Bulgarian, Chinese, Hindi, Urdu, Japanese, and Arabic instead of English fallback. Offline notes still describe a short staff cash queue, not an offline-only POS.

## Guest orders, signup, and staff sessions

After placing a dine-in order, changing quantity, removing a line, or cancelling now needs the same table PIN as placing the order. Take-away and staff menu links stay PIN-free, matching place-order. Guests cannot change or cancel an order that is already paid or completed.

On `/register`, a second click or passkey tap while signup is in flight is ignored. A concurrent signup with the same mailbox rolls back and reports that the email is already registered, so one owner account cannot leave a second restaurant behind. Two restaurants may still share a display name; the platform **All tenants** list already shows **Id**, **Created**, and **Owner** so operators can tell those rows apart.

The congratulations worker now skips already-sent, backoff, unverified, and other ineligible restaurants before the batch of 40, so a later verified signup still gets the once-only welcome mail after the oldest restaurants in the window have been handled. Signup congratulations wait about an hour after a failed SMTP send, and a tick stops after the first failure.

After password login with authenticator 2FA on, the short-lived pending token cannot call staff or platform APIs or open the staff WebSocket until the one-time code succeeds. After a password change or reset, a previous staff access token can no longer open live order and reservation updates. Staff browsers now open those live updates with the session cookie, so the access token is not put in the socket URL.

## Also shipped in the same window

- On a phone-width landing, the header register button stays fully visible in every UI language. Longer labels such as German `Jetzt QR-Speisekarte erstellen` and French `Créez votre menu QR maintenant` wrap under the language picker instead of clipping at the edge.
- On a phone-width booking page, switching the guest language to Arabic no longer runs the month-calendar weekday names together. English (`Mon`-`Sun`) and Spanish (`lun`-`dom`) short names are unchanged.
- On marketing pages, scrolling to the footer and clicking **News** now shows the news heading at the top of the list, including a second click while already on `/news`.
- Creating a product no longer keeps a client-chosen id or image filename. A product tax must belong to the same restaurant. Replacing a product photo only removes that restaurant's own previous photo.
- Creating, updating, or CSV-importing a table now rejects a missing floor or a floor that belongs to another restaurant.
- On the platform overview, the empty **All tenants** search field shows the full placeholder, and the **Usage over time** chart keeps the last x-axis date fully readable.

All of the above is drawn from real CHANGELOG entries - no filler, no customer names.
