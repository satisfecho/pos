# Waiter floor: Free now on paid selected table

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/564
- **564**

## Problem / goal
On `/waiter`, when a **paid** table is selected, show a **Free now** button **below New order** so the waiter can close the table session after guests leave and return the table to available - without leaving the floor. Parent epic #519. Related: Pay dialog #559, New order on table detail #547. Backend already has `POST /tables/{table_id}/close`. Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Table detail: when the selected table/order is **paid** (payment chip paid / payable session still open), show **Free now** under **New order**.
- One tap → call existing `POST /tables/{id}/close` (same staff close permissions elsewhere); toast success (prefer global staff toast #563); refresh floor so the table shows free/available.
- Hide or disable when the table is already free, unpaid with open check (Pay first), or user lacks permission.
- Prefer **no confirm** when already paid and close is safe; optional confirm only if product rules require it for non-empty open tickets.
- Instant feel: no Save button; background update + toast.
- Reuse close API; do not invent a second free path unless close is insufficient for paid-only cases - document any unpaid guard.
- Out of scope: auto-free after N minutes paid; cleaning checklist product (can link service-run later).
- i18n; update `0116`; smoke on free-now path (`test:waiter-floor` or equivalent).
- Work on `development`.
