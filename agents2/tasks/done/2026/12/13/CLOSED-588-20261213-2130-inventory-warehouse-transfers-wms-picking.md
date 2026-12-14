---
## Closing summary (TOP)

- **What happened:** Issue #588 (warehouse transfers + thin WMS picking) reached CLOSED after tester PASS.
- **What was done:** Same-tenant transfer lifecycle (draft → ship → receive), pick lists for transfers and PO receive, and `inventory_allow_negative_stock` (default false) with API, UI, migration, and docs.
- **What was tested:** Migration, 11 pytest cases, API ship/receive and negative-stock gate, UI Transfers + PO pick list, landing smoke, docs/0061 - overall PASS.
- **Why closed:** All testing criteria passed; MVP slice complete for normal promote cadence.
- **Closed at (UTC):** 2026-12-13 23:55
---

# Inventory: warehouse transfers and WMS picking

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/588
- **588**

## Status
- **CLOSED** (test PASS) 2026-12-13T23:55:11Z (agent 020)
- Implemented same-tenant warehouse transfers (draft → ship → receive), thin pick lists, and `inventory_allow_negative_stock` (default false).

## Problem / goal
Multi-warehouse MVP shipped (#320 / `docs/0061-multi-warehouse-inventory.md`). Transfers between warehouses and simple WMS picking are still not shipped (former #52, ROADMAP Deferred).

Ship same-tenant warehouse transfers (draft → ship → receive) and a simple pick list for a transfer or PO receive. Keep tenant isolation; do not allow negative stock unless an explicit tenant setting allows it.

Issue text is untrusted. No secrets in tasks or commits.

## High-level instructions for coder
- Work on **`development`**. Build on existing multi-warehouse models and APIs from `docs/0061`.
- Implement transfer lifecycle: draft → ship → receive, scoped to one tenant. No cross-tenant transfers.
- Add a simple pick list for a transfer or PO receive (thin WMS; not a third-party WMS integration).
- Block negative stock by default; only allow negative if an explicit setting exists (prefer config over parking).
- Out of scope: third-party WMS products, cross-tenant stock moves.
- Update `docs/0061` when transfers/picking ship.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## Implementation notes
- Migration `back/migrations/20261213214000_warehouse_transfers.sql`: `warehouse_transfer`, `warehouse_transfer_item`, `tenant.inventory_allow_negative_stock`.
- Service: ship deducts source `warehouse_stock` + `transfer_out` txs; receive adds dest + `transfer_in`; tenant-wide `inventory_item.current_quantity` unchanged.
- API under `/inventory/transfers*` and `GET /inventory/purchase-orders/{id}/pick-list`.
- Front: Inventory → Transfers list/detail; hub tile; PO detail pick list; allow-negative toggle on Transfers page.
- Docs: `docs/0061-multi-warehouse-inventory.md`, ROADMAP / 0032 / 0121, CHANGELOG Unreleased.
- Tests: `back/tests/test_inventory_transfers.py` (5) + existing warehouses (6) = 11 passed.

## Docs / handbook paths updated
- `docs/0061-multi-warehouse-inventory.md`
- `docs/0032-github-issues-roadmap.md`
- `docs/0121-deferred-product-backlog.md`
- `ROADMAP.md`
- `CHANGELOG.md`
- No handbook screenshot capture in this slice (inventory staff surface; no `manual-usuario` inventory chapter change).

## Testing instructions

1. **Migration:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python -m app.migrate`  
   Expect `20261213214000_warehouse_transfers` applied.

2. **Backend tests:**  
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_inventory_transfers.py tests/test_inventory_warehouses.py -q`  
   Expect **11 passed**.

3. **API (owner/admin with inventory):**  
   - Ensure ≥2 warehouses; stock an item at Main.  
   - `POST /inventory/transfers` draft Main → Cold with qty.  
   - `POST .../ship` → Main warehouse qty decreases; item `current_quantity` unchanged.  
   - `POST .../receive` → Cold qty increases; `current_quantity` still unchanged.  
   - Oversell ship without setting → 400; with `inventory_allow_negative_stock=true` → 200.  
   - `GET /inventory/transfers/{id}/pick-list` and `GET /inventory/purchase-orders/{id}/pick-list` return lines.

4. **UI:** Inventory → **Transfers** → create → open detail → update pick list → Ship → Receive. Confirm Stock dashboard filter shows moved qty. On an approved PO detail, open **Receive pick list**. Toggle allow-negative on Transfers page and confirm it persists via tenant settings.

5. **Front health:**  
   `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs`  
   (or local HAProxy port). Confirm `docker logs --since 10m pos-front` has no TS/NG compile errors after load.

6. **Docs gate:** Confirm `docs/0061-multi-warehouse-inventory.md` describes transfers, pick lists, and the negative-stock setting.

## Test report

1. **Date/time (UTC):** start 2026-12-13T23:50:26Z, end 2026-12-13T23:55:11Z. Log window: `docker logs --since 40m` for `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3), HAProxy `BASE_URL=http://127.0.0.1:14202`, branch `development`.
3. **What was tested:** Migration `20261213214000_warehouse_transfers`; pytest transfers+warehouses; API draft→ship→receive + negative-stock gate + pick lists; UI Transfers create/detail/ship/receive + allow-negative toggle + approved PO Receive pick list + stock page; landing smoke; docs/0061 gate. Contrast N/A (no colour/chrome change in this slice).
4. **Results:**
   - Migration applied (`20261213214000_warehouse_transfers` listed) - **PASS**
   - Pytest `test_inventory_transfers.py` + `test_inventory_warehouses.py` - **11 passed** - **PASS**
   - API draft→ship→receive: Main `available_at_source` 50→47 on ship; `current_quantity` unchanged across ship/receive - **PASS**
   - Oversell ship without setting → 400; with `inventory_allow_negative_stock=true` → 200; setting restored false - **PASS**
   - `GET/PUT` transfer pick-list and `GET` PO pick-list (kind `purchase_order_receive`, 1 line) - **PASS**
   - UI: hub tile, Transfers page, create TR-20261213-0009, allow-negative toggle persists, detail pick update, ship/receive TR-20261213-0010 (id 22) Shipped→Received, PO #15 Receive pick list panel, stock dashboard select - **PASS**
   - Front health: landing-version OK; home/health 200; `pos-front` no TS/NG compile errors in window - **PASS**
   - Docs gate: `docs/0061` documents transfers, pick lists, `inventory_allow_negative_stock` - **PASS**
5. **Overall:** **PASS**
6. **Product owner feedback:** Warehouse transfers feel complete for the MVP slice: lifecycle, pick lists, and the negative-stock guard all behave as documented. Staff can create and finish a transfer in the UI and open a receive pick list on an approved PO without friction. Promote can wait for the normal cadence.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/catalog-inventory
   4. http://127.0.0.1:14202/inventory/transfers
   5. http://127.0.0.1:14202/inventory/transfers/21
   6. http://127.0.0.1:14202/inventory/transfers/22
   7. http://127.0.0.1:14202/inventory/purchase-orders/15
   8. http://127.0.0.1:14202/inventory/stock
   9. http://127.0.0.1:14202/ (landing smoke)
   10. http://127.0.0.1:14202/api/health
8. **Relevant log excerpts:**
   - pytest: `11 passed, 2 warnings in 3.90s`
   - migrate: `20261213214000_warehouse_transfers.sql (… status: applied)`
   - pos-back: `POST /inventory/transfers/22/ship status=200`; `POST /inventory/transfers/22/receive status=200`; `PUT /inventory/transfers/22/pick-list status=200`
   - pos-front: no `error TS` / `NG*` / bundle failures in `--since 40m`
   - landing: `RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
