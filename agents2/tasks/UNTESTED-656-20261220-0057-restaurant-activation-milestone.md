# Restaurant activation milestone

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/656
- **656**

## Status
- **UNTESTED** - Agent 010 shipped the 3 distinct staff-login-days KPI as a once-per-tenant activation event.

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
