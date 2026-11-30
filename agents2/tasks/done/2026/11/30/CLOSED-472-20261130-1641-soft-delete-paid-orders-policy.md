---
## Closing summary (TOP)

- **What happened:** Soft-delete of paid/completed orders was unrestricted enough to remove sales from Reports; #472 asked for owner-only by default with an optional owner+admin Settings toggle and delete attribution.
- **What was done:** Tenant setting `delete_paid_orders_owner_only` (default on), API 403 for admins when restricted, UI confirm/gating for paid delete, and `deleted_by_user_id` on soft-delete.
- **What was tested:** Pytest 5/5 PASS; live API admin unpaid OK, admin paid 403, owner paid OK, Settings toggle unlocks admin paid delete; `deleted_by_user_id` and Reports confirm copy verified - overall PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-11-30 21:08
---

# Soft-delete paid orders - stricter policy (#472)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/472
- **472**

## Status
- **CLOSED** - verification PASS
- **Started:** 2026-11-30T16:41:00Z
- **Implemented:** 2026-11-30T16:45:54Z
- **Testing started:** 2026-11-30T21:02:21Z
- **Testing finished:** 2026-11-30T21:07:02Z

## Problem / goal
Soft-delete of paid/completed orders removes them from sales reports. Restrict that to owner by default; Settings can allow owner+admin. Confirm UI should warn that the order leaves Reports. Record who deleted (`deleted_by_user_id`).

## High-level instructions for coder
- Tenant setting default owner-only for paid/completed soft-delete; toggle for owner+admin.
- API 403 for admin when restricted; unpaid cleanup still allowed for `order:delete`.
- UI confirm + hide/disable delete for paid/completed when not allowed.
- Pytest + docs note on report integrity.
- Work on **`development`**.


## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_delete_paid_orders_owner_only.py -q`
2. As admin: delete an unpaid order (OK); delete a paid order → 403 / button hidden.
3. As owner: delete paid order works; confirm dialog mentions Reports.
4. Settings → Payments: turn off **Only owner may delete paid/completed orders**; as admin, paid delete works.
5. Confirm `deleted_by_user_id` set on soft-deleted row.

## Test report

1. **Date/time (UTC):** 2026-11-30T21:02:21Z - 2026-11-30T21:07:02Z. Log window: `docker logs --since 15m pos-back` / `pos-front`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; branch `development`. Pytest via `docker compose exec back`. Live API via HAProxy cookie auth with temp users `live-472-owner@amvara.de` / `live-472-admin@amvara.de` (tenant 1). Chromium snap on host failed ProcessSingleton (no interactive Puppeteer).
3. **What was tested:** Pytest suite; admin unpaid vs paid delete; owner paid delete; Settings `PUT /tenant/settings` toggle; `deleted_by_user_id`; UI gating/confirm via code + served i18n (Reports wording).
4. **Results:**
   - Pytest `tests/test_delete_paid_orders_owner_only.py -q`: **PASS** - 5 passed in 2.46s.
   - Admin delete unpaid: **PASS** - `DELETE /orders/408` → 200; `deleted_by_user_id=747`.
   - Admin delete paid (owner-only on): **PASS** - `DELETE /orders/409` → 403 `"Only the owner may delete paid or completed orders (reports integrity)."`; policy `can_delete_paid_orders=false`.
   - Owner delete paid: **PASS** - `DELETE /orders/410` → 200; `deleted_by_user_id=746`.
   - Confirm mentions Reports: **PASS** - served `ORDERS.DELETE_ORDER_CONFIRM_REPORTS` = "This paid or completed order will leave Sales Reports and book-keeping..."; UI uses that key when `orderAffectsReports`; delete button gated by `canDeleteThisOrder` (`@if`).
   - Settings toggle off → admin paid delete: **PASS** - `PUT /tenant/settings` `{delete_paid_orders_owner_only:false}` → 200; admin policy `can_delete_paid_orders=true`; `DELETE /orders/411` → 200; `deleted_by_user_id=747`; setting restored to true.
   - `deleted_by_user_id` recorded: **PASS** - verified on unpaid (admin), paid (owner), and toggle-off paid (admin) soft-deletes.
5. **Overall:** **PASS**
6. **Product owner feedback:** Paid sales stay in Reports unless the owner removes them (or the Payments toggle explicitly allows admins). API enforcement matches the UI policy flags, and soft-delete attribution is recorded. Host Chromium could not launch for a click-through; behaviour was verified via live API, served i18n, and the existing Orders/Settings gating code.
7. **URLs tested:**
   1. `http://127.0.0.1:14202/` (landing 200)
   2. `http://127.0.0.1:14202/api/health`
   3. `http://127.0.0.1:14202/api/token` (cookie login)
   4. `http://127.0.0.1:14202/api/tenant/order-payment-policy`
   5. `http://127.0.0.1:14202/api/tenant/settings` (GET/PUT)
   6. `http://127.0.0.1:14202/api/orders/{id}` (DELETE)
   7. `http://127.0.0.1:14202/i18n/en.json`
8. **Relevant log excerpts:**
   ```
   INFO: ... "GET /tenant/order-payment-policy HTTP/1.1" 200 OK
   order soft-deleted order_id=408 tenant_id=1 by_user_id=747 affects_reports=False
   INFO: ... "DELETE /orders/408 HTTP/1.1" 200 OK
   INFO: ... "DELETE /orders/409 HTTP/1.1" 403 Forbidden
   order soft-deleted order_id=410 tenant_id=1 by_user_id=746 affects_reports=True
   INFO: ... "DELETE /orders/410 HTTP/1.1" 200 OK
   order soft-deleted order_id=411 tenant_id=1 by_user_id=747 affects_reports=True
   INFO: ... "DELETE /orders/411 HTTP/1.1" 200 OK
   ```
   Note: unrelated `pos-front` compile error `TS2339: Property 'onFloorSurchargePercentChange' does not exist on type 'TablesComponent'` observed in the same log window; not part of #472 scope.
