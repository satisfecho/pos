# Reports (Sales & Revenue)

Reports give restaurant owners and admins revenue analysis from paid orders: date range, summary, breakdown by product, category, table, waiter, and payment method (cash / TPV / card), with simple charts and CSV/Excel export.

![Reports - date range, summary, by product/category/table/waiter and payment method](screenshots/reports.png)

![Reports - by payment method (cash, card terminal, Stripe, daily and category breakdown)](screenshots/reports-payment-method.png)

## Access

- **Route:** `/reports`
- **Permission:** `report:read` (owner, admin, and **accountant**)
- **Sidebar:** "Reports" link with chart icon (visible to anyone with `report:read`)
- **Accountant role (#474):** Reports-only staff - can open Reports and export CSV/Excel; no order edits, mark-paid, settings, products, or user management. Assign under Users. Login lands on `/reports`.

## Data source

- **Orders:** Only **paid** or **completed** orders in the selected date range (and not soft-deleted).
- **Revenue date:** `paid_at` if set, otherwise `created_at`.
- **Items:** Excludes items that are removed by customer or cancelled.

### Soft-delete and report integrity (#472)

- Soft-delete (`DELETE /orders/{id}`) sets `deleted_at` / `deleted_by_user_id` and removes the order from lists and from these reports.
- Tenant setting **`delete_paid_orders_owner_only`** (default **true**): only the **owner** may soft-delete **paid** or **completed** orders. Admins may still delete unpaid/test orders. Settings → Payments can allow **owner+admin** for paid/completed when the toggle is off.
- See also [0071-split-bill.md](0071-split-bill.md) cash-control notes.

## Features

| Feature | Description |
|--------|-------------|
| **Date range** | From / To (default: last 30 days). All report data is filtered by this range. |
| **Quick range presets (#541)** | Buttons under the date inputs fill From/To and reload. Existing: Today, Last 7 days, This week, This month, Previous month. Added: Yesterday, Last 30 days, This/Previous quarter (calendar Q1-Q4 Jan-Mar … Oct-Dec; full quarter), **YTD** (1 Jan → today), This year / Last year (full calendar years). Local browser calendar dates; fiscal-year start is out of scope. |
| **Summary** | Total revenue (cents), total orders, **average payment per client** (revenue ÷ orders), reservation count, and daily series (date, revenue, order count). |
| **Reservations** | Total reservations in the date range (by `reservation_date`) and breakdown by source: **Public (book page)** (reservations with token) vs **Staff** (no token). Shown in summary card and "By source" block; Excel export includes a Reservations sheet. |
| **Overbooking slots** | Count of reservation time slots in the selected date range where party/guest demand exceeds venue capacity (`reservations.overbooking_slots_count`). Shown as a summary card only when the count is **greater than 0**. Design and prevention behaviour: [0025-reservation-overbooking-detection.md](0025-reservation-overbooking-detection.md). |
| **By product** | Product name, category (from Product), quantity sold, revenue. Table + bar chart. |
| **By category** | Category, quantity, revenue. Table + bar chart. |
| **By table** | Table name, revenue, order count. Table + bar chart. |
| **By waiter** | Waiter name (table’s assigned waiter or floor default), revenue, order count. Table + bar chart. |
| **By payment method (#470, #542)** | Totals by `payment_method` from non-voided `order_payment` legs (cash, terminal, stripe, revolut, crypto, other, …). Split bills attribute each leg; order-level `split` is not used as a single total. Primary UI is one compact table with inline share bar and **%** (no duplicate standalone chart). Includes daily series plus optional breakdowns by category and by table. See screenshot above (`reports-payment-method.png`). |
| **Export CSV** | Downloads the summary daily data as CSV (or choose `report=payment_method` / `payment_method_daily` / `payment_method_category` / `payment_method_table`). |
| **Export Excel** | Downloads a workbook with sheets: Summary, Reservations, By Product, By Category, By Table, By Waiter, By payment method, Payment method daily, Payment method by category, Payment method by table. |
| **Order change audit** | Owner/admin: who marked paid, unmarked, deleted, or edited items. See [0096](0096-order-change-audit.md). |
| **(moved)** Login / security activity | Owner/admin login history and security events live under **Settings → Security** (not Reports). See [0105](0105-tenant-activity-audit.md) and #543. |

Charts are CSS-only (no extra JS libs). Currency comes from tenant settings (same as Orders).

## API

- **GET `/reports/sales?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD`**  
  Returns combined report: `summary` (includes `average_revenue_per_order_cents`), `reservations` (total, by_source, **`overbooking_slots_count`**), `by_product`, `by_category`, `by_table`, `by_waiter`, **`by_payment_method`**, **`by_payment_method_daily`**, **`by_payment_method_and_category`**, **`by_payment_method_and_table`**. Requires auth and `report:read`.

- **GET `/reports/export?from_date=...&to_date=...&format=csv|xlsx&report=summary|products|category|table|waiter|payment_method|payment_method_daily|payment_method_category|payment_method_table`**  
  Returns file download. For `format=xlsx`, all report types are included in one workbook; `report` is ignored. For CSV, `report` selects which dataset to export.

### Payment method attribution (#470)

- Prefer non-voided **`order_payment`** rows (amount + method per leg). See [0071-split-bill.md](0071-split-bill.md).
- When a leg has **`order_payment_item`** allocations, category totals use those line amounts.
- Amount-only legs allocate the non-tip portion across the order’s item categories by revenue share.
- Paid orders with **no** payment legs fall back to `Order.payment_method` and item revenue (+ tip).

## Testing

Puppeteer smoke test: login as owner or admin, open `/reports`, assert page and date range load.

```bash
cd front && BASE_URL=http://127.0.0.1:4202 HEADLESS=1 LOGIN_EMAIL=... LOGIN_PASSWORD=... npm run test:reports
```

See [testing.md](testing.md) for full test list.
