# Screenshots

This folder holds screenshots used in the main [README.md](../../README.md) and in feature docs to give a visual overview of POS2.

## Screenshots

### Orders

Orders list with order cards, status, items, and actions.

![Orders list at /orders](orders.png)

### Kitchen display

Full-screen view for the kitchen. Used in the [main README](../../README.md) screenshot collage. See [docs/0015-kitchen-display.md](../0015-kitchen-display.md).

![Kitchen display at /kitchen](kitchen.png)

### Reports (Informes)

Date range, summary cards, by product/category/table/waiter, and by payment method (cash / TPV). See [docs/0016-reports.md](../0016-reports.md).

![Reports at /reports](reports.png)

![Reports by payment method (#470)](reports-payment-method.png)

### Reservations

Reservations list and management. See [docs/0011-table-reservation-user-guide.md](../0011-table-reservation-user-guide.md).

![Reservations at /reservations](reservations.png)

### Tables

Tables canvas and floor plan.

![Tables at /tables](tables.png)

### Waiter floor

Staff service screen at `/waiter` (plan + side rail). Used in the public handbook. See [docs/0116-waiter-floor-design.md](../0116-waiter-floor-design.md). Recapture: `npm run capture-waiter-floor --prefix front`.

![Waiter floor at /waiter](waiter-floor.png)

![Table detail with assign waiter](waiter-floor-table-detail.png)

![Overflow menu: themes, legend, zoom](waiter-floor-overflow-themes.png)

![Waitlist Seat dialog](waiter-floor-waitlist-seat.png)

![Pay dialog from Waiter floor](waiter-floor-pay.png)

### Customer menu

Customer-facing menu at `/menu/{table_token}`: products, cart, place order. Used in the [main README](../../README.md) screenshot collage.

![Customer menu](menu.png)

### Provider dashboard

Provider catalog management. See [docs/0014-provider-portal.md](../0014-provider-portal.md).

![Provider dashboard at /provider](provider.png)

### Public Satisfecho Delivery

Guest checkout at `/delivery/{tenantId}`. See [docs/0053-satisfecho-delivery-order-channel.md](../0053-satisfecho-delivery-order-channel.md).

![Public delivery checkout](delivery.png)

### Public waiting list

Walk-in join form at `/waitlist/{tenantId}`. See [docs/0011-table-reservation-user-guide.md](../0011-table-reservation-user-guide.md) (Waiting list).

![Public waiting list](waitlist.png)

### Courier portal

Courier home after `/courier/login` (Available / Mine / Completed). See [docs/0053-satisfecho-delivery-order-channel.md](../0053-satisfecho-delivery-order-channel.md).

![Courier portal home](courier.png)

### Platform operator

Operator dashboard at `/platform`. See [docs/0059-platform-operator-portal.md](../0059-platform-operator-portal.md).

![Platform operator dashboard](platform.png)

All tenants grid: the empty search placeholder stays fully readable; **Client logins** stacks the count above the muted last-login date; **Menu** and **Details** stay separate (#657).

![Platform All tenants grid](platform-tenants-grid.png)

### MCP / Agents (Settings)

Settings → MCP / Agents (`/settings#mcp`). Secrets (`smcp_…`) are redacted in captures. See [docs/0108-tenant-mcp.md](../0108-tenant-mcp.md) (#495, #538).

![MCP settings overview](mcp-settings-overview.png)

![MCP create key / one-time secret (redacted)](mcp-settings-create-key.png)

![MCP key list](mcp-settings-keys.png)

![MCP recent activity](mcp-settings-activity.png)

### Public MCP / Agents discovery (#706)

Public marketing and handbook surfaces for optional tenant MCP keys. Demo data only; no live secrets.

![Features list MCP / Agents card](features-mcp-card.png)

![MCP / Agents feature detail](feature-mcp-agents.png)

![User manual MCP / Agents subsection](manual-mcp-agents.png)

---

## File reference

| File | Where it's used |
|------|------------------|
| `orders.png` | - |
| `kitchen.png` | Main README (screenshot collage); docs/0015-kitchen-display.md |
| `reports.png` | docs/0016-reports.md |
| `reports-payment-method.png` | docs/0016-reports.md (cash / TPV overview #470) |
| `reservations.png` | docs/0011-table-reservation-user-guide.md |
| `tables.png` | - |
| `waiter-floor.png` | docs/0116-waiter-floor-design.md; handbook `front/public/manual-usuario/img/waiter-floor.png` |
| `waiter-floor-table-detail.png` | docs/0116-waiter-floor-design.md (table detail / assign waiter) |
| `waiter-floor-recent-order.png` | docs/0116-waiter-floor-design.md (#645 recent order dialog); handbook `front/public/manual-usuario/img/waiter-floor-recent-order.png` |
| `waiter-floor-overflow-themes.png` | docs/0116-waiter-floor-design.md (overflow / themes) |
| `waiter-floor-waitlist-seat.png` | docs/0116-waiter-floor-design.md (waitlist Seat) |
| `waiter-floor-pay.png` | docs/0116-waiter-floor-design.md (Pay / Free now) |
| `menu.png` | Main README (screenshot collage) |
| `provider.png` | docs/0014-provider-portal.md |
| `delivery.png` | docs/0053-satisfecho-delivery-order-channel.md (optional) |
| `waitlist.png` | docs/0011-table-reservation-user-guide.md (optional) |
| `courier.png` | docs/0053-satisfecho-delivery-order-channel.md (optional) |
| `platform.png` | docs/0059-platform-operator-portal.md (optional) |
| `platform-tenants-grid.png` | docs/0059-platform-operator-portal.md (#657) |
| `mcp-settings-overview.png` | docs/0108-tenant-mcp.md (#495) |
| `mcp-settings-create-key.png` | docs/0108-tenant-mcp.md (#495) |
| `mcp-settings-keys.png` | docs/0108-tenant-mcp.md (#495) |
| `mcp-settings-activity.png` | docs/0108-tenant-mcp.md (#495) |
| `features-mcp-card.png` | Public `/en/features` MCP / Agents card (#706) |
| `feature-mcp-agents.png` | Public `/en/features/mcp-agents` (#706) |
| `manual-mcp-agents.png` | Public `/en/manual-usuario` MCP / Agents subsection (#706) |
| `settings-printing.png` | docs/0070-hardware-printing.md (#674 kitchen ticket layout); handbook `front/public/manual-usuario/img/settings-printing.png` |

---

### Lighthouse / CWV lab (#565, remeasure #599)

| File | Use |
|------|-----|
| `lighthouse-satisfecho-de-mobile-2026-12-06.jpg` | Baseline mobile lab (Performance 56; LCP 5.9s; CLS 0.594; Agentic 1/3) - `docs/0117` / #565 |
| `lighthouse-satisfecho-de-image-delivery-2026-12-06.jpg` | Baseline opportunity: hero `/landing/hero-pos-restaurant.jpg` oversized + not modern format (~235 KiB) - #565 |
| `lighthouse-satisfecho-de-mobile-2026-12-13.png` | Production remeasure after #565 (Performance 93; LCP 3.1s; CLS 0; Agentic 2/3) - `docs/0117` / #599 |

## Capturing screenshots

For automatic (Puppeteer) and manual capture steps, see [how-to-capture-screenshots-automatically.md](how-to-capture-screenshots-automatically.md).

**Handbook + layout (#556):** When a feature changes on-screen layout, refresh matching images here and under **`front/public/manual-usuario/img/`**. Keep ~24-48px margin, crop to the relevant UI, avoid huge empty chrome, and never commit secrets or live PII. Details live in the capture guide.
