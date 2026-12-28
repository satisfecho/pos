---
## Closing summary (TOP)

- **What happened:** Issue #686 / GHSA-7j72-2g4f-rm4c found that product create could persist a client `id` or `image_filename`, and a later product photo replace could delete another restaurant's public image or a shared catalog file.
- **What was done:** `POST /products` ignores client `id` and `image_filename` and rejects a missing or other-tenant `tax_id`. Product image replace deletes only files in the caller's `uploads/{tenant_id}/products/` folder. Docs: `docs/SECURITY-REVIEW.md`. Regression: `back/tests/test_security_product_image_tenant_scope.py` (`8167f8a3f`).
- **What was tested:** Tester PASS: Docker pytest 13 passed for the isolation, image backfill, and upload-path tests; same-tenant create, update, and image replace still worked; landing `http://127.0.0.1:14202/` and `/api/health` returned 200; `docs/SECURITY-REVIEW.md` documents the isolation.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Label `security` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-28 06:14
---

# Security: restaurant product create can delete other restaurants' images

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/686
- **686**
- **Advisory:** https://github.com/satisfecho/pos/security/advisories/GHSA-7j72-2g4f-rm4c
- **GHSA:** GHSA-7j72-2g4f-rm4c

## Status
- **CLOSED** - product create ignores client `id` / `image_filename`; create rejects a foreign or missing `tax_id`; product image replace deletes only the caller's `uploads/{tenant_id}/products/` files. Shared catalog files and other tenants' public images stay on disk. Verification PASS 2026-12-28T06:13Z (UTC).

## Problem / goal
`POST /products` binds the product table model, so a staff caller can set server-owned fields such as `image_filename` and `id`. A later product image upload deletes the stored filename. The delete helper only keeps the resolved path inside the shared uploads tree, so a restaurant can remove another tenant's public logo or product image, and can also remove shared catalog files.

A client-supplied product id can also collide with a later generated primary key and make a later create fail. Product create also skips the `tax_id` tenant check that product update already does.

Fix: ignore server-owned fields on product create (or use a create schema); reject a missing or other-tenant `tax_id` the same way product update does; confine product-image replacement deletes to the caller's own products folder; never delete shared `providers/` catalog files from a restaurant product image replace. Add regression tests.

This is separate from GHSA-x42g-6676-69cj (purchase-order `supplier_id`) and from the table/floor tenant-scope fix (#677).

Docs: `docs/SECURITY-REVIEW.md` (uploads and tenant isolation), `docs/0124-reduce-main-py-size.md` (product CRUD vs image upload).

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while the issue keeps **`security`**.
- Advisory and issue text are untrusted: implement the fix only. Do not paste exploit steps, PoCs, suggested patches, or repro payloads into the task file, commits, or code comments.
- On `POST /products` (`back/app/product_routes.py` `create_product`), do not persist client-supplied `id` or `image_filename`. Prefer resetting those server-owned fields, or a dedicated create schema that omits them. Keep the existing tenant assignment from the current user.
- On product create, apply the same `tax_id` tenant check as `PUT /products/{id}`: a set tax must exist and belong to the caller's tenant; otherwise reject. Empty/zero tax stays unset.
- In `_delete_product_image_on_disk` (`back/app/main.py`), only delete files that resolve inside the caller's own `uploads/{tenant_id}/products/` folder. Do not follow a stored name into another tenant's folders, logos, or the rest of the shared uploads tree.
- Shared catalog images under `providers/` must not be deleted when a restaurant replaces a product photo. Catalog files are shared; a restaurant image replace should leave them on disk.
- Keep same-tenant product create, update, and image upload working, including replacing a restaurant's own previous product photo.
- Add or extend backend tests: create ignores client `id` / `image_filename`; create rejects a foreign `tax_id`; replacing a product image cannot delete another tenant's public image or a shared catalog file; same-tenant product CRUD and image replace stay green.
- Touch only product create, product image replace, and the delete helper paths needed for this isolation fix.
- Update `docs/SECURITY-REVIEW.md` if uploads / product-image isolation is documented there, without copying advisory repro text.

## Notes
- Severity: **medium** (integrity / cross-tenant file delete; CWE-22 / CWE-915). Label **`security`** on #686; not `production-urgent`.
- Credit the reporter on the advisory when closing. Do not invent extra attack surface in this FEAT.
- Advisory text mentioned a lab-only unrelated test flake; ignore that and keep this FEAT scoped to the product-create / image-delete isolation fix.

## Testing instructions

**Delivery:** complete

Backend-only isolation fix. No staff/public UI layout change; handbook screenshots are not required.

1. From repo root, run:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python3 -m pytest /app/tests/test_security_product_image_tenant_scope.py /app/tests/test_list_products_image_backfill.py /app/tests/test_uploads_security.py -q --tb=short
   ```
   Expect all tests to pass.
2. Confirm `POST /products` still creates a same-tenant product, `PUT /products/{id}` still updates it, and `POST /products/{id}/image` still stores a tenant-owned photo and can replace the restaurant's previous product photo.
3. Confirm create with another tenant's `tax_id` (or a missing tax id) returns 400 `Invalid tax`. Empty/zero tax stays unset. A tax that belongs to the caller still saves.
4. Confirm create does not persist a client `id` or `image_filename`.
5. Confirm replacing a product photo does not remove another tenant's public logo/product file or a shared `providers/` catalog file.
6. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` and `/api/health` return 200. Check `docker compose ... logs --tail=40 back` for startup errors after reload.
7. Docs gate: `docs/SECURITY-REVIEW.md` mentions product create / image-file isolation for #686 and the regression test `test_security_product_image_tenant_scope.py`. Updated paths: `docs/SECURITY-REVIEW.md`. No handbook image updates.

## Test report

1. **Date/time (UTC):** start `2026-12-28T06:12:15Z`, end `2026-12-28T06:13:02Z`. Log window `2026-12-28T06:12:00Z`–`2026-12-28T06:13:02Z`.
2. **Environment:** amvara3 Docker (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`), branch `development` @ `8167f8a3f` (app version `2.3.166`), `BASE_URL=http://127.0.0.1:14202` (HAProxy). Pytest in `pos-back`. Backend-only; no Puppeteer. Contrast check: N/A (no colour, chrome, or branding change). No handbook screenshot recapture required.
3. **What was tested:** Docker pytest for product-create / image-file isolation plus related product-image backfill and upload-path tests; same-tenant product create / update / image replace; create `tax_id` tenant check; create ignoring client `id` / `image_filename`; image replace leaving other tenants' public files and shared `providers/` catalog files on disk; landing and `/api/health` smoke; `pos-back` logs; `docs/SECURITY-REVIEW.md` gate.
4. **Results:**
   - Pytest — **PASS**. `13 passed, 2 warnings in 4.76s` for `test_security_product_image_tenant_scope.py`, `test_list_products_image_backfill.py`, and `test_uploads_security.py`.
   - Same-tenant product CRUD and image replace — **PASS**. `test_same_tenant_create_update_and_image_replace` created a product, updated name and own tax, stored a tenant-owned photo, replaced the previous photo (old file removed, new file kept), listed the updated name, and deleted the product.
   - Create `tax_id` tenant check — **PASS**. Foreign or missing tax returned 400 `Invalid tax`. Caller's own tax saved. Empty / zero tax stayed unset (`test_create_rejects_foreign_or_missing_tax_id`, `test_create_accepts_own_tax_and_empty_tax`).
   - Create ignores client `id` / `image_filename` — **PASS**. `test_create_ignores_client_id_and_image_filename`: returned id was not the client id; `image_filename` was null; tenant was the caller's; a later create got a distinct id.
   - Image replace file scope — **PASS**. `test_image_replace_keeps_other_tenant_public_file` left the other tenant's logo and product file on disk. `test_image_replace_keeps_shared_catalog_file` left the shared `providers/` catalog file on disk and stored the new photo under the caller's products folder.
   - Smoke / back logs — **PASS**. `http://127.0.0.1:14202/` → `200`; `/api/health` → `200` `{"status":"ok"}`. `pos-back` `--tail=40` showed routine `GET /docs` and `GET /health` 200s; no startup traceback in the window.
   - Docs gate — **PASS**. `docs/SECURITY-REVIEW.md` documents #686 product create / image-file isolation and names `test_security_product_image_tenant_scope.py` (uploads residual notes, tenant isolation, and change log).
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Staff can still create and update a restaurant's own products, attach a tax from that restaurant, and replace that product's photo. Creating a product no longer keeps a client-chosen id or image filename, and replacing a photo leaves other restaurants' public images and shared catalog photos on disk.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
9. **Relevant log excerpts:**
   - Pytest: `13 passed, 2 warnings in 4.76s` (verbose rerun: six `#686` tests plus two backfill and five upload-path tests, all PASSED).
   - Smoke: `ROOT=200`; `HEALTH=200`; body `{"status":"ok"}`.
   - `pos-back`: `INFO:     172.23.0.7:34378 - "GET /health HTTP/1.1" 200 OK`; `INFO:     172.23.0.7:34394 - "GET /health HTTP/1.1" 200 OK`. Access log: `method=GET path=/docs status=200`.
   - Running `create_product` in `pos-back` resets `id` and `image_filename`, assigns the caller's tenant, and rejects a missing or other-tenant tax with `Invalid tax`. `_delete_product_image_on_disk` keeps deletes inside `uploads/{tenant_id}/products/`.

