# Strict must-pay-to-close setting (#465)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/465
- **465**

## Status
- **WIP** - implementation complete; moving to UNTESTED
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
