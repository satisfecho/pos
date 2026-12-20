# Restaurant activation milestone

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/656
- **656**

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
