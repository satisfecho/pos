---
## Closing summary (TOP)

- **What happened:** Issue #656 asked to add a restaurant activation KPI of at least 3 successful staff logins on different calendar days, keeping the existing first-* milestone emails.
- **What was done:** Platform activation now claims once-per-tenant `three_login_days` from distinct Europe/Madrid `login_event` days (login path and worker scan); `/platform/settings` and the activation API expose `event_three_login_days`; first-* milestones stay in place (`adcc46486`).
- **What was tested:** Tester PASS — activation and login-event pytest 16 passed (two days and same-day repeats do not claim; three distinct days claim once); settings GET/PUT and `/platform/settings` checkbox passed; front build, smoke, landing, and docs gate passed.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-20 02:25
---

# Restaurant activation milestone

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/656
- **656**

## Status
- **CLOSED** - Agent 020 PASS 2026-12-20T02:25Z. Three distinct Madrid staff-login days claim `three_login_days` once; settings API/UI expose the new toggle; first-* milestones stay in place.

## Implementation
- New event key `three_login_days` on `platform_tenant_activation_event`. Distinct calendar days use Europe/Madrid from `login_event.logged_in_at`. Failed logins are not stored.
- Claim on successful tenant login (`login_events.record_login_success`) and from the activation worker scan. Idempotent unique marker.
- Settings column `event_three_login_days` default true; master switch stays default off. `/platform/settings` checkbox + API field + i18n.
- First-* milestone emails unchanged. Dashboard has no existing "activated" restaurant label.
- Migration: `back/migrations/20261220011500_activation_three_login_days.sql`
- Docs: `docs/0123-platform-activation-notifications.md`, `docs/0059-platform-operator-portal.md`

## Problem / goal
Platform operators already get optional once-per-tenant “Restaurant activation milestone” emails for first menu item, table, public slug, order, and staff invite (`docs/0123-platform-activation-notifications.md`, `back/app/platform_activation.py`). The product ask is to adapt that activation milestone to a KPI of **at least 3 logins on different days**.

Add that KPI as a restaurant activation milestone: a tenant counts as reaching it when successful staff logins exist on at least three distinct calendar days. Keep the existing first-* milestones. Use stored `login_event` rows (successful logins only). Prefer a documented timezone already used by platform mail (Europe/Madrid) for “different days”.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules.
- Read issue #656 and `docs/0123-platform-activation-notifications.md`. Current event keys live in `back/app/platform_activation.py`; markers are `platform_tenant_activation_event`; settings are on `/platform/settings` and `GET`/`PUT` `/platform/activation-notifications/settings`.
- Add a once-per-tenant activation event for the KPI: at least 3 successful staff logins on different calendar days. Count distinct days from `login_event.logged_in_at` for that tenant. Failed logins do not count. Three logins on the same calendar day do not qualify.
- Claim the event when the third distinct day is reached (login path and/or the existing activation worker). Stay idempotent like the other milestones. Default the per-event toggle on when the master activation switch is on, matching the other events.
- Add the matching platform settings checkbox, API field, and i18n. Keep master default off.
- Include the new milestone in the existing activation email body (tenant contact/usage already documented). Do not dump extra PII.
- If the platform dashboard already labels a restaurant “activated”, align that label with this KPI or show the new milestone clearly; do not silently drop the first-* emails.
- Update `docs/0123-platform-activation-notifications.md` and `back/tests/test_platform_activation.py` (two days do not fire; three distinct days fire once; same-day repeats do not fire).
- Keep the change small; no unrelated platform insights redesign.

## Testing instructions

**Delivery:** complete

1. Apply migration if needed, then backend tests (Docker):
   ```bash
   docker compose exec -T back python -m app.migrate --check
   docker compose exec -T back python3 -m pytest /app/tests/test_platform_activation.py /app/tests/test_login_events.py -q
   ```
   Expect: two distinct Madrid login days do not claim `three_login_days`; three same-day logins do not claim; three distinct days claim once; a later claim is a no-op; worker scan claims a qualifying tenant once. Existing first-menu claim tests still pass.

2. Settings API (platform JWT): `GET /platform/activation-notifications/settings` includes `event_three_login_days`. `PUT` can turn that toggle off. Master `enabled` default remains off.

3. UI: log in at `/platform/login`, open `/platform/settings`. Activation section shows the new checkbox **Staff logged in on 3 different days** (i18n key `PLATFORM_SETTINGS.EVENT_THREE_LOGIN_DAYS`). Saving keeps the other first-* toggles.

4. Front build: `docker logs --since 10m pos-front` (or compose logs front) must show bundle generation complete and no TS/NG errors from the settings change. Served settings chunk includes `ev_three_login_days`.

5. Smoke: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` returns 200. Optional: `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front` (needs Node + Chrome on the host).

6. Docs/images updated:
   - `docs/0123-platform-activation-notifications.md`
   - `docs/0059-platform-operator-portal.md`
   - No handbook screenshots (platform operator surface; one extra checkbox)

7. Do **not** dump owner emails or other tenant PII into the test report. Do not use `@example.com` as a mail recipient.

## Test report

1. **Date/time (UTC):** start 2026-12-20T02:21:27Z; log window 2026-12-20T02:21:27Z–02:24:37Z.
2. **Environment:** amvara3; `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml` (HAProxy `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development` (`019d9198a`). Pytest in `pos-back`. Puppeteer via `ghcr.io/puppeteer/puppeteer:latest` (`HEADLESS=1`). Host snap Chromium / `docker logs` CLI were not used; container json logs were read instead. Platform login hash was synced with `ensure_platform_operator` before API/UI checks.
3. **What was tested:** Testing instructions 1–7: migration check, activation + login-event pytest, settings GET/PUT, `/platform/settings` checkbox and save, front compile + served chunk, smoke + landing Puppeteer, docs gate. Contrast of the new checkbox label on the settings card.
4. **Results:**
   - Migration: **PASS** — `python -m app.migrate --check` reported schema `20261220011500` applied (`20261220011500_activation_three_login_days.sql`).
   - Backend pytest (`test_platform_activation.py`, `test_login_events.py`): **PASS** — 16 passed in 2.52s. Two Madrid days do not claim; same-day repeats do not claim; three distinct days claim once; later claim is a no-op; worker scan claims once; first-menu claim tests still pass.
   - Settings API: **PASS** — platform cookie session `GET /platform/activation-notifications/settings` included `event_three_login_days=true`; `PUT` set it false; restore returned true. Live master `enabled` stayed false. Model default for master remains off. First-* toggles stayed true. No recipient addresses recorded.
   - UI: **PASS** — `/platform/settings` showed **Staff logged in on 3 different days**. Save kept first-* toggles (menu/table/QR/order/staff all on) and master off after reload. Label contrast `rgb(55, 65, 81)` on `rgb(255, 255, 255)` is above WCAG AA.
   - Front build: **PASS** — last `Application bundle generation complete` at `2026-12-20T01:39:49Z`; no TS/NG errors since 01:20Z. No rebuild in the 10 minutes before this run because settings sources were unchanged. Served `/chunk-RWF5DGK3.js` contains `ev_three_login_days`. `/i18n/en.json` has `EVENT_THREE_LOGIN_DAYS`.
   - Smoke: **PASS** — `GET /` 200; `GET /api/health` 200. Landing Puppeteer printed `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.`
   - Docs gate: **PASS** — `docs/0123-platform-activation-notifications.md` and `docs/0059-platform-operator-portal.md` exist and describe the 3 distinct Europe/Madrid login-day milestone. Handbook screenshots not required.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Operators can treat “staff logged in on 3 different days” as a quiet, once-per-restaurant activation signal without losing the earlier first-* emails. The settings checkbox is visible, save-safe, and the master switch stays off until someone opts in. Ready for closer archive.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
   3. `http://127.0.0.1:14202/api/token?scope=platform`
   4. `http://127.0.0.1:14202/api/platform/activation-notifications/settings`
   5. `http://127.0.0.1:14202/platform/login`
   6. `http://127.0.0.1:14202/platform`
   7. `http://127.0.0.1:14202/platform/settings`
   8. `http://127.0.0.1:14202/i18n/en.json`
   9. `http://127.0.0.1:14202/chunk-RWF5DGK3.js`
9. **Relevant log excerpts:**
   - migrate: `Database is up to date (version 20261220011500)`
   - pytest: `16 passed, 2 warnings in 2.52s`
   - HAProxy: `GET /api/platform/activation-notifications/settings` 200; `PUT` 200 at 2026-12-20T02:23:29Z; restore `PUT` 200
   - HAProxy UI: `GET /platform/settings` 200 at 2026-12-20T02:23:49Z
   - front json log: `Application bundle generation complete. [0.401 seconds] - 2026-12-20T01:39:49.753Z`
   - landing: `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.`
   - smoke: `GET /` 200; `GET /api/health` 200 at 2026-12-20T02:22:06Z

