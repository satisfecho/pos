---
## Closing summary (TOP)

- **What happened:** Waiters with mark-paid could also unmark paid; cash control needed a default managers-only restriction with a venue override.
- **What was done:** Tenant Access rights roles gate unmark-paid (default owner/admin); API returns 403 when restricted; UI hides Unmark paid; Settings checkboxes restore waiter access; docs note in 0071.
- **What was tested:** Pytest 5/5 PASS; waiter 403 and Unmark hidden; owner unmark works; Access rights toggle restore then re-restrict; docs verified - overall PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-11-30 18:45
---

# Restrict unmark-paid for waiters (#471)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/471
- **471**

## Status
- **TESTING** → **CLOSED** (PASS)
- **Started:** 2026-11-30T16:38:00Z
- **Implemented:** 2026-11-30T16:40:42Z
- **Tested:** 2026-11-30T18:37:08Z - 2026-11-30T18:44:20Z

## Problem / goal
Waiters with `order:mark_paid` can also call `PUT /orders/{id}/unmark-paid`. Cash control needs default restriction so only owner/admin can clear paid, with a Settings toggle for venues that want the old behaviour.

## High-level instructions for coder
- Tenant setting (default strict): only owner/admin may unmark-paid; optional Settings toggle restores waiter unmark.
- API 403 when restricted; UI hides Unmark paid for roles without access.
- Pytest + docs note in 0008 or 0071.
- Work on **`development`**.


## Testing instructions
1. `docker compose exec back python3 -m pytest tests/test_unmark_paid_managers_only.py -q`
2. As waiter: mark an order paid, confirm **Unmark paid** is hidden; direct `PUT /orders/{id}/unmark-paid` returns 403.
3. As owner/admin: Unmark paid still works.
4. Settings → Payments: turn off **Only owner/admin may unmark paid**, save; as waiter, Unmark paid appears and works.
5. Turn the setting back on (default strict).


## Follow-up (Access rights panel)
- Settings → **Access rights** configures \`unmark_paid_roles\` (owner/admin/waiter checkboxes).
- Paid-order soft-delete toggle also lives on that panel (#472).

## Test report

1. **Date/time (UTC):** 2026-11-30T18:37:08Z start - 2026-11-30T18:44:20Z end. Log window: `docker logs --since 30m pos-back` (and pos-front for build health).
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on branch `development`; `BASE_URL=http://127.0.0.1:14202` (HAProxy amvara3-style bind). Pytest inside `pos-back`. UI via `ghcr.io/puppeteer/puppeteer:latest` (`--network host`).
3. **What was tested:** Pytest `tests/test_unmark_paid_managers_only.py`; live API waiter 403 / owner unmark / Access-rights role toggle restore; UI Unmark paid hidden for waiter and visible for owner; Settings Access rights checkboxes; docs note in `docs/0071-split-bill.md`.
4. **Results:**
   - Pytest suite **PASS** - `5 passed` in ~2.4s (`docker compose exec back python3 -m pytest tests/test_unmark_paid_managers_only.py -q`).
   - Waiter `PUT /orders/{id}/unmark-paid` when managers-only **PASS** - HTTP 403 `Your role may not unmark paid orders (cash control / Access rights).` (order 253; also reconfirmed after restore).
   - Waiter policy `can_unmark_paid=false` **PASS** - `GET /tenant/order-payment-policy` as waiter.
   - Owner unmark-paid **PASS** - HTTP 200 `{"status":"unmarked","order_id":253,...}`; UI shows **Unmark paid** in paid status dropdown (`unmarkVisible: 1`).
   - Settings allow waiter then restore strict **PASS** - `PUT /tenant/settings` with `unmark_paid_roles=["owner","admin","waiter"]` → waiter unmark 200 and `can_unmark_paid=true`; restore `["owner","admin"]` → `unmark_paid_managers_only=true`, waiter unmark 403 again.
   - Access rights UI **PASS** - `/settings?section=access-rights`: waiter unchecked, admin/owner checked, owner disabled; `data-testid=settings-access-rights-section` present. (UI lives under Access rights, not Payments; matches task follow-up.)
   - Docs **PASS** - `docs/0071-split-bill.md` section *Unmark paid cash control (#471)*.
5. **Overall:** **PASS**
6. **Product owner feedback:** Default cash control correctly blocks waiters from clearing paid while owners keep Unmark paid in the orders status menu. Access rights checkboxes make the venue override obvious, and restoring owner+admin-only puts the API back to 403. Ready to archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/staff/orders (waiter + owner contexts)
   4. http://127.0.0.1:14202/settings
   5. http://127.0.0.1:14202/settings?section=access-rights#access-rights
   6. API: `GET /api/tenant/order-payment-policy`, `PUT /api/orders/253/unmark-paid`, `PUT /api/orders/253/mark-paid`, `PUT /api/tenant/settings`
8. **Relevant log excerpts (last section):**
```
INFO:     172.23.0.7:46796 - "PUT /orders/253/unmark-paid HTTP/1.1" 403 Forbidden
INFO:     172.23.0.7:46808 - "PUT /orders/253/unmark-paid HTTP/1.1" 200 OK
INFO:     172.23.0.7:46836 - "PUT /tenant/settings HTTP/1.1" 200 OK
INFO:     172.23.0.7:46864 - "PUT /orders/253/unmark-paid HTTP/1.1" 200 OK
INFO:     172.23.0.7:46878 - "PUT /tenant/settings HTTP/1.1" 200 OK
INFO:     172.23.0.7:57498 - "PUT /orders/253/unmark-paid HTTP/1.1" 403 Forbidden
```
Puppeteer summary: waiter `can_unmark_paid=false`, Unmark hidden with paid badges open; owner `can_unmark_paid=true`, label `Unmark paid` visible; Access rights section OK. Evidence file: `tmp/test-471-ui.log`.
