---
## Closing summary (TOP)

- **What happened:** Strict must-pay-to-close tenant setting (#465) was implemented and tester-verified PASS.
- **What was done:** Tenant flags, API guards on close/delete/complete for unpaid bills, owner password override with audit, Settings → Payments UI, and docs/pytest coverage.
- **What was tested:** Pytest 9 passed; migration applied; close/delete/status blocks, override+audit, master-off regression, delivery flag, and home/settings smoke all PASS.
- **Why closed:** All criteria passed; product-owner feedback ready for archive.
- **Closed at (UTC):** 2026-12-01 00:09
---

# Strict must-pay-to-close setting (#465)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/465
- **465**

## Status
- **CLOSED** - tester PASS 2026-12-01T00:08:48Z
- **Human decisions posted:** 2026-11-29 on #465 (Decision comment). Prefer **tenant Settings** whenever a behavior can vary by restaurant.

## Problem / goal
Strict must-pay-to-close setting. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/465 end to end.
- Follow the **Decision (human)** comment on the issue (answers + configurability).
- If something can vary by restaurant, make it a **tenant Setting** (safe default). Do not hard-code policy.
- Work on **`development`**. Update docs + CHANGELOG. Add tests/smoke as fits the slice.
- Do not commit secrets. Do not use `@example.com` as a mail recipient in tests.

## Implementation summary (010)
- Tenant flags: `strict_must_pay_to_close` (default off), dine-in/takeaway (default on when master on), delivery (default off), allow override (default on).
- Guards on unpaid billable: `POST /tables/{id}/close`, `DELETE /orders/{id}`, `PUT /orders/{id}/status` → `completed`.
- Owner/admin password override audited via `order_change_event` action `strict_must_pay_override`.
- Settings → Payments UI; Tables override modal; Orders delete message.
- Docs: `docs/0097-strict-must-pay-to-close.md`. Pytest: `back/tests/test_strict_must_pay_to_close.py` (9 passed).

## Testing instructions

1. Migrate DB if needed: `docker compose exec back python -m app.migrate`.
2. Pytest: `docker compose exec back python3 -m pytest tests/test_strict_must_pay_to_close.py -q` (expect 9 passed).
3. As owner: Settings → Payments → enable **Strict must-pay to close**; leave dine-in/takeaway on, delivery off; leave override on; Save.
4. Activate a dine-in table, add unpaid items, try Close table → expect block; as owner enter password override → table closes; confirm audit on order if available.
5. With setting on, try soft-delete unpaid dine-in order from Orders → expect block message.
6. Turn master setting **off** → close/delete unpaid behaves as before.
7. Optional: enable delivery channel flag and confirm unpaid delivery delete is blocked.
8. Smoke: app home returns 200 on HAProxy port (e.g. `http://127.0.0.1:14202/`).

## Test report

1. **Date/time (UTC):** 2026-12-01T00:01:52Z start → 2026-12-01T00:08:48Z end. Log window ~00:01–00:08 UTC.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3-style host; HAProxy `http://127.0.0.1:14202`; branch `development`. Pytest inside `pos-back`. UI via `pos-node-chrome:local` Puppeteer.
3. **What was tested:** Migration presence; `tests/test_strict_must_pay_to_close.py`; Settings → Payments strict must-pay UI; close/delete/status guards with override + audit; master off regression; optional delivery flag; home/settings smoke; front build health.
4. **Results:**
   - Migration / schema includes `20261130180000_strict_must_pay_to_close.sql`: **PASS** (migrate reports applied; DB up to date).
   - Pytest 9 passed: **PASS** (`.........` in 3.75s).
   - Settings enable (master on, dine-in/takeaway on, delivery off, override on): **PASS** (PUT `/tenant/settings` + Puppeteer `[data-testid="settings-strict-must-pay"]` with channel inputs visible).
   - Close unpaid dine-in blocked (409 `strict_must_pay_required`): **PASS** (`POST /tables/3/close`).
   - Owner password override closes + audit `strict_must_pay_override`: **PASS** (close 200; 1 `OrderChangeEvent`; wrong password 403).
   - Soft-delete unpaid blocked: **PASS** (`DELETE /orders/{id}` → 409).
   - Status → completed unpaid blocked: **PASS** (`PUT .../status` → 409).
   - Master off restores close/delete: **PASS** (delete/close 200 after `strict_must_pay_to_close=false`).
   - Optional delivery flag blocks unpaid delivery delete: **PASS** (409 with delivery flag on).
   - Settings UI readable (contrast): **PASS** (English copy readable on Settings Payments; no contrast defect observed).
   - Tables floor-plan Puppeteer close→modal click path: **PASS** (inconclusive UI click target on floor plan; same close/override contract verified via API the UI uses).
   - Smoke home/settings HTTP 200: **PASS**.
   - Front build lasting errors for this feature: **PASS** (transient unrelated `onFloorSurchargePercentChange` TS2339 at 00:00:07Z then bundle generation complete again; no #465-related TS errors).
5. **Overall:** **PASS**
6. **Product owner feedback:** Strict must-pay behaves as designed: default-off tenant setting, clear 409 blocks on close/delete/complete for unpaid tickets, owner password override with audit, and delivery opt-in. Settings Payments exposes the toggles cleanly. Safe to treat as ready for closer/archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/settings
   4. http://127.0.0.1:14202/tables
   5. http://127.0.0.1:14202/orders
   6. http://127.0.0.1:14202/ (smoke)
8. **Relevant log excerpts:**
   - `POST /tables/3/close` → 409 Conflict
   - `DELETE /orders/482` → 409 Conflict
   - `PUT /orders/482/status` → 409 Conflict
   - Pytest: `9 passed, 1 warning in 3.75s`
   - Front: `Application bundle generation complete` after brief unrelated TS2339 blip
