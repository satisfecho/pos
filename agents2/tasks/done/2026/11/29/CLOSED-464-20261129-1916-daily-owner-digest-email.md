---
## Closing summary (TOP)

- **What happened:** Daily owner digest email (#464) was implemented and verification passed.
- **What was done:** Tenant settings + migration, digest worker/heartbeat, Settings Email UI with i18n, docs/CHANGELOG, and pytest coverage for send/idempotency/SMTP skip.
- **What was tested:** Migration, 9 pytest cases, worker start log, HTTP smoke, Settings UI/API digest fields, front build - overall **PASS** (live SMTP inbox poll skipped; covered by tests).
- **Why closed:** All tester criteria passed.
- **Closed at (UTC):** 2026-12-01 00:36
---

# Daily owner digest email (#464)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/464
- **464**

## Status
- **TESTING** started 2026-12-01T00:32:07Z; verification complete **PASS** → **CLOSED**.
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

## Test report

1. **Date/time (UTC):** start 2026-12-01T00:32:07Z, end 2026-12-01T00:35:09Z. Log window ~00:28-00:35Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (+ amvara3 overlay already running). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced). Browser via `pos-node-chrome:local` + Chromium.
3. **What was tested:** Migration `20261130170500`, pytest owner digest suite, worker start log, HTTP smoke `/` and `/settings`, Settings → Email digest UI enable/save + `GET/PUT /tenant/settings` fields, front build health for digest (no digest-related TS errors), docs/CHANGELOG presence. Live SMTP mailbox send skipped; idempotency + SMTP-skip covered by pytest.
4. **Results:**
   - Migration applied (`20261130170500_daily_owner_digest.sql` status applied; DB up to date): **PASS** - migrate output lists the migration as applied.
   - Pytest `tests/test_owner_digest.py`: **PASS** - `9 passed` in ~3.7s (twice).
   - Owner digest worker started: **PASS** - `pos-back` log `Owner digest worker started (runs every 5 minutes)` (e.g. 2026-12-01 00:31:51,699).
   - Smoke HTTP: **PASS** - `/` → 200, `/settings` → 200 on `127.0.0.1:14202`.
   - Settings UI + API fields: **PASS** - Puppeteer found title + `daily_owner_digest_enabled`; enable + send time `06:30` saved; API GET showed `enabled=true`, `send_time=06:30`; earlier cookie API roundtrip also OK (defaults off / `07:00`). Tenant restored to digest off afterward.
   - Idempotent send / SMTP skip: **PASS** (pytest helpers + DB cases); no live inbox poll on this host.
   - Front build: **PASS** for this feature - latest `Application bundle generation complete` (00:31:54Z). Transient unrelated `floor_surcharge_percent` TS2551 earlier in the window recovered; not digest-related.
5. **Overall:** **PASS**
6. **Product owner feedback:** Owners can turn on a morning digest from Settings → Email with safe defaults (off until enabled). Save path and API fields behave as documented; worker is running on the stack. Live mailbox delivery still depends on tenant/global SMTP being configured.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/settings
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/dashboard
   5. http://127.0.0.1:14202/settings?section=email
   6. http://127.0.0.1:14202/settings?section=email#email
   7. http://127.0.0.1:14202/api/token (login)
   8. http://127.0.0.1:14202/api/tenant/settings (GET/PUT)
8. **Relevant log excerpts:**
   - `pos-back`: `Owner digest worker started (runs every 5 minutes)` (2026-12-01 00:31:51,699)
   - `pos-front`: `Application bundle generation complete. [3.090 seconds] - 2026-12-01T00:31:54.219Z`
   - pytest: `9 passed, 1 warning in 3.74s`
