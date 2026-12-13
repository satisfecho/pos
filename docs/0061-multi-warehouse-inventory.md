# Multi-warehouse inventory (almacenes)

**Status:** MVP shipped (#320). Warehouse transfers + thin WMS pick lists shipped (#588).  
**Related:** umbrella [#52](https://github.com/satisfecho/pos/issues/52), `docs/0050-github-issue-52-split-plan.md` Issue 1, `docs/0032-github-issues-roadmap.md`.

## What it does

Tenants can define **multiple stock locations** (warehouses), e.g. Main kitchen, cold room, bar.

- Each tenant gets an implicit default warehouse named **Main** (created on first list or by migration).
- **Receive goods** (purchase order) and **stock adjust** attribute quantity to a chosen warehouse.
- **Stock dashboard** can filter levels by warehouse.
- Per-location quantities live in `warehouse_stock`; `inventory_item.current_quantity` remains the tenant-wide total for COGS / sales deductions.
- **Warehouse transfers** move stock between two warehouses of the same tenant: **draft → ship → receive**. Ship deducts the source location; receive adds the destination. Tenant-wide `current_quantity` does not change (qty is in transit after ship until receive).
- **Pick lists** (thin WMS): transfer pick list with optional `quantity_picked`; PO receive pick list shows remaining qty to put away.
- **Negative stock:** blocked by default on warehouse ship and subtract/waste adjust. Tenant setting `inventory_allow_negative_stock` (default `false`) can allow it. Toggle lives on Inventory → Transfers.

## API

| Method | Path | Notes |
|--------|------|--------|
| GET/POST | `/inventory/warehouses` | List (ensures default) / create |
| PUT/DELETE | `/inventory/warehouses/{id}` | Update; soft-delete non-default with zero stock |
| POST | `/inventory/items/{id}/adjust` | Optional `warehouse_id`; blocks negative warehouse qty unless setting on |
| POST | `/inventory/purchase-orders/{id}/receive` | Optional `warehouse_id` |
| GET | `/inventory/purchase-orders/{id}/pick-list` | Remaining receive lines (#588) |
| GET | `/inventory/stock-levels?warehouse_id=` | Filter by location |
| GET/POST | `/inventory/transfers` | List / create draft transfer (#588) |
| GET/PUT | `/inventory/transfers/{id}` | Detail / update draft |
| POST | `/inventory/transfers/{id}/ship` | Deduct source warehouse |
| POST | `/inventory/transfers/{id}/receive` | Add destination warehouse |
| POST | `/inventory/transfers/{id}/cancel` | Cancel draft only |
| GET/PUT | `/inventory/transfers/{id}/pick-list` | Read / update picked qty |

## Non-goals

- Full WMS barcode multi-bin / third-party WMS products
- Sale COGS deducting from a non-default warehouse (sales still update global item qty / FIFO batches)
- Cross-tenant / multi-branch logistics - that is **hub fulfillment** on restaurant groups ([0069](0069-branch-hub-fulfillment.md)), not warehouses

## UI

Inventory nav → **Warehouses**, **Transfers**, Purchase Orders, Stock. Adjust and receive dialogs include a warehouse selector. Stock dashboard has an “All warehouses” filter. Transfer detail supports ship / receive and pick list. PO detail can show a remaining-receive pick list.

## Migration

- `#320`: `back/migrations/20260726132730_inventory_warehouse.sql`
- `#588`: `back/migrations/20261213214000_warehouse_transfers.sql` (`warehouse_transfer`, `warehouse_transfer_item`, `tenant.inventory_allow_negative_stock`)
