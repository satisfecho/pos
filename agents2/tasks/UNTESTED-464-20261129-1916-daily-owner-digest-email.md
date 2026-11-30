# Daily owner digest email (#464)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/464
- **464**

## Status
- **Implemented 2026-11-30T17:06:00Z** by 010 (feature coder). Human decisions on #464 applied.
- Defaults shipped: digest **off**; send **07:00** in tenant timezone (else Europe/Madrid); recipients = verified owner/admin + optional extra emails; unpaid + low-stock toggles default **on** when digest is on; channel mix included; idempotent one send/day; skip if SMTP missing.

## Problem / goal
Daily owner digest email. Owner revenue and ease of use. See issue for full scope, out of scope, questions, and suggested defaults.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/464 end to end.
- Follow the **Decision (human)** comment on the issue (answers + configurability).
- If something can vary by restaurant, make it a **tenant Setting** (safe default). Do not hard-code policy.
- Work on **`development`**. Update docs + CHANGELOG. Add tests/smoke as fits the slice.
- Do not commit secrets. Do not use `@example.com` as a mail recipient in tests.

## What changed
- Migration `20261130170500_daily_owner_digest.sql`: tenant digest settings + `daily_owner_digest_last_sent_on`.
- Backend: `owner_digest.py`, `owner_digest_worker.py` (5 min heartbeat), lifespan wiring in `main.py`, `Tenant` / `TenantUpdate` + settings PUT.
- Frontend: Settings → Email block for enable / send time / unpaid / low-stock / extra emails; i18n keys `SETTINGS.DAILY_OWNER_DIGEST_*`.
- Docs: `docs/0095-daily-owner-digest.md` + README/CHANGELOG.
- Tests: `back/tests/test_owner_digest.py` (9 passed).

## Testing instructions
1. Migrate: `docker compose exec back python -m app.migrate` (expect `20261130170500` applied).
2. Pytest: `docker compose exec back python3 -m pytest tests/test_owner_digest.py -q` (expect 9 passed).
3. Back logs: after restart, expect `Owner digest worker started (runs every 5 minutes)`.
4. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` → 200; `/settings` → 200.
5. Manual: Settings → Email → enable **Daily owner digest**, set send time, save; confirm GET `/tenant/settings` shows fields. With SMTP configured and time in the past, wait for worker tick (or temporarily lower interval in a test) and confirm one email + `daily_owner_digest_last_sent_on` stamped; second tick same day does not re-send.
6. Front build: `docker logs --since 5m pos-front` shows `Application bundle generation complete` (no TS errors for digest fields).
