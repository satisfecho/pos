# This week in Satisfecho: MCP, dish-ready alerts, QR labels, and product detail

Recent releases from the public CHANGELOG (versions 2.3.0 through 2.3.4) focused on integrations, kitchen-to-floor signal, clearer table QR cards, and richer guest browsing.

## Tenant MCP / Claude API keys

Owners can create hashed `smcp_` integration keys under Settings → MCP / Claude. Keys use Bearer Streamable HTTP at `/mcp` with scopes for read and menu write, plus audit activity and dedicated rate limits. Write-scope keys can call read tools as well, so one key is enough for most Claude-style workflows. Docs live in `docs/0108-tenant-mcp.md`.

## Dish-ready floor alerts

When kitchen or bar marks a dish ready, assigned waiters hear a distinct sound (and optional vibrate) on any staff screen - not only Orders. Tenants can optionally broadcast to all floor roles, and kitchen/bar cards get **Call pickup** to re-ping the floor with a short cooldown.

## Table QR card labels

Printed and on-screen table QR cards now show a large table name (and number hint when useful) plus the public platform host, so staff can identify tables without scanning. The QR payload remains the full `/menu/{token}` URL.

## Public menu product detail

Guests on Satisfecho Delivery and table QR menus can open a full-screen product sheet: large image, optional description and ingredients, swipe or prev/next between neighbours, and close via X, backdrop, or Escape. Add-to-cart from the sheet still feeds checkout.

## Also shipped around the same window

- Combine open table orders for a single payment bill
- Settings printing controls (paper width, test kitchen / bar / receipt)
- Staff Edit order reliability when a table session is inactive
- Menu **Pay later** when Immediate payment is off

All of the above is drawn from real CHANGELOG entries - no filler, no customer names.
