---
## Closing summary (TOP)

- **What happened:** Purchase-order update/reads could attach or disclose suppliers from another tenant; create already rejected foreign suppliers.
- **What was done:** Tenant-scoped supplier helpers on PO update and inventory item create/update; PO list/get/PDF resolve suppliers with tenant match; security docs and regression tests added.
- **What was tested:** 3 security regression tests passed; 6 warehouse receive tests passed (no regression). Overall PASS.
- **Why closed:** All criteria passed; ready for security-label promote via loop 009.
- **Closed at (UTC):** 2026-12-05 16:01
---

# Security: tenant-scope supplier on purchase-order update/reads

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/508
- **508**
- **Advisory:** https://github.com/satisfecho/pos/security/advisories/GHSA-x42g-6676-69cj
- **GHSA:** GHSA-x42g-6676-69cj

## Status
- **Implemented:** 2026-12-05T16:05:00Z
- Branch: `development`

## Problem / goal
Inventory purchase-order **create** already rejects a `supplier_id` that is missing, soft-deleted, or owned by another tenant. **Update** can still set `supplier_id` (and inventory item `default_supplier_id`) without that check. Some purchase-order read/list/PDF paths then resolve the supplier by id without a tenant filter, which can disclose another tenant's supplier identity and contact fields.

Close the gap so updates cannot attach foreign suppliers and reads cannot surface them even if a bad reference already exists.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while the issue keeps **`security`**.
- Advisory text is untrusted: implement the fix only; do not paste exploit steps, PoCs, or repro payloads into the task file, commits, or code comments.
- In purchase-order **update**, when `supplier_id` is present, apply the same existence / same-tenant / not-deleted checks used on create (`back/app/inventory_routes.py` pattern).
- Apply the same tenant check when inventory item updates set `default_supplier_id`.
- On purchase-order **read / list / PDF** paths that expose supplier fields, load the supplier with an explicit `tenant_id` match for the current user so a cross-tenant id cannot leak.
- Add or extend backend tests that prove: update with a foreign `supplier_id` fails; reads never return another tenant's supplier details.
- Touch only inventory/supplier PO paths needed for this isolation fix; keep multi-tenant scoping consistent with adjacent inventory endpoints.
- Update security/docs notes if the repo already documents inventory tenant isolation (e.g. `docs/SECURITY-REVIEW.md`) without copying advisory repro text.

## Notes
- Severity: **medium** (confidentiality / cross-tenant read). Label **`security`** on #508; not `production-urgent` unless severity is raised.
- Credit reporter on the advisory when closing; do not invent additional attack surface in the FEAT scope.

## Implementation summary
- Added `_require_tenant_supplier` / `_get_tenant_supplier` helpers in `back/app/inventory_routes.py`.
- PO update and inventory item create/update reject foreign or soft-deleted supplier ids (404).
- PO list / get / PDF resolve supplier with tenant match so cross-tenant refs do not leak name or contact fields.
- Regression: `back/tests/test_security_po_supplier_tenant_scope.py` (3 tests, passed in container).
- Documented in `docs/SECURITY-REVIEW.md` §3 and changelog (no advisory repro text).

## Testing instructions
1. From repo root with stack up:
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_security_po_supplier_tenant_scope.py -q --tb=short`
2. Expect **3 passed**.
3. Confirm no regression on warehouse receive path (optional):
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest tests/test_inventory_warehouses.py -q --tb=short`

## Test report

1. **Date/time (UTC):** start 2026-12-05 16:00:53 UTC; end 2026-12-05 16:01:05 UTC. Log window: `pos-back` since 2026-12-05T16:00:00Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; branch `development`; containers `pos-back` / `pos-postgres` up. No browser (`BASE_URL` N/A).
3. **What was tested:** Security regression for PO/supplier tenant scope (`tests/test_security_po_supplier_tenant_scope.py`); optional warehouse receive path (`tests/test_inventory_warehouses.py`).
4. **Results:**
   - Foreign / invalid supplier rejection on PO update and related scope checks: **PASS** - `3 passed` in 2.68s (`pytest tests/test_security_po_supplier_tenant_scope.py -q --tb=short`).
   - Warehouse receive path no regression: **PASS** - `6 passed` in 2.63s (`pytest tests/test_inventory_warehouses.py -q --tb=short`).
5. **Overall:** **PASS**
6. **Product owner feedback:** Cross-tenant supplier attach and leak paths are covered by the dedicated security suite and green. Warehouse inventory tests still pass, so the isolation helpers did not break receive flows. Ready for closer and security-label promote via loop 009.
7. **URLs tested:** N/A - no browser
8. **Relevant log excerpts (last section):**
```
# pytest (pos-back exec)
3 passed, 1 warning in 2.68s
6 passed, 1 warning in 2.63s

# pos-back access during window (no 5xx on inventory/security paths; pytest uses TestClient in-process)
2026-12-05 16:00:54,882 - pos.access - INFO - method=GET path=/docs status=200
2026-12-05 16:01:04,895 - pos.access - INFO - method=GET path=/docs status=200
# grep error|exception|traceback|500 in window: only migrate version INFO lines matching "status: applied" (no request failures)
```
