---
## Closing summary (TOP)

- **What happened:** Issue #598 first-slice WhatsApp reminders (Meta ContentSid template + optional per-tenant Twilio + view/cancel URL) was implemented on development and verified by the tester.
- **What was done:** Closing summary prepended; task archived under `agents2/tasks/done/` via `move-agent-task-to-done.sh`. GitHub #598 commented, agent workflow labels removed, issue closed.
- **What was tested:** Tester overall PASS - pytest 9/9, migration applied, Settings WhatsApp fields + empty-token wipe protection, book CTA vs Contact WhatsApp, docs/handbook gates; live Twilio optional skipped.
- **Why closed:** All required testing criteria passed; optional live Twilio sandbox left out of scope for this slice.
- **Closed at (UTC):** 2026-12-13 23:21
---

# WhatsApp: Meta-approved templates and per-tenant provider

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/598
- **598**

## Status
Implemented on **development** (010). Ready for tester.

## Problem / goal
Reservation WhatsApp reminders already send via global Twilio (`docs/0024-whatsapp-reminder-notes.md`). Gaps: no Meta-approved template / `ContentSid`, credentials are platform-only, and the WhatsApp body does not include the public view/cancel link that email already has.

First slice: support an approved template id from tenant or env, optional per-tenant WhatsApp credentials with fallback to platform Twilio, and include the view/cancel URL when a public reservation token exists.

Work on **`development`**. Do not commit Twilio tokens or WhatsApp secrets. Out of scope: SMS win-back (#592), waitlist SMS paging (#579).

## What shipped
- Env `TWILIO_WHATSAPP_CONTENT_SID` and tenant field `whatsapp_content_sid`. When set, Twilio Messages API uses `ContentSid` + `ContentVariables` (`1` name, `2` restaurant, `3` date, `4` time, `5` party size, `6` view/cancel URL) instead of free-form `Body`. Default remains platform Twilio + plain body (sandbox).
- Optional tenant Twilio SID, From, and Auth Token (Fernet-encrypted at rest). Complete tenant triple overrides platform `TWILIO_*`; partial values fall back to platform. Token is write-only; GET returns `whatsapp_twilio_auth_token_set`.
- Staff **Send reminder** and the 24h/2h heartbeat pass `view_url` whenever `token` + `PUBLIC_APP_BASE_URL` exist (no longer gated on email).
- Settings → Email: Twilio/template fields. Public Contact WhatsApp number is unchanged (`wa.me` CTA).
- Docs: `docs/0024-whatsapp-reminder-notes.md`, handbook `front/public/manual-usuario/content/en.html` and `es.html`.

## Testing instructions

1. **pytest (no live Twilio):** from repo root with stack up:
   `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T back python3 -m pytest /app/tests/test_whatsapp_reminder.py -q`
   Expect 9 passed. Covers ContentSid payload vs Body+view URL, tenant vs platform creds, GET/PUT does not leak the auth token.
2. **Migration:** `docker compose exec back python -m app.migrate --check` should list `20261213204500_tenant_whatsapp_twilio` as applied.
3. **UI:** Log in as owner/admin → Settings → Email. Confirm **WhatsApp reminders (Twilio)** fields (ContentSid, SID, token, from). Save with empty token must not wipe a previously stored token. Public book-page WhatsApp button still uses Contact WhatsApp, not Twilio.
4. **Docs gate:** `docs/0024-whatsapp-reminder-notes.md` operator checklist must describe ContentSid, per-tenant fallback, and view/cancel URL. Handbook Email section in `front/public/manual-usuario/content/en.html` and `es.html` mentions optional restaurant Twilio vs platform sender. Screenshot of Email settings with the new block is optional for this slice (layout addition only; existing `settings` screenshots still valid for other sections).
5. **Live Twilio (optional, sandbox):** booked reservation with phone + token; **Send reminder**; Twilio debugger shows Body with view URL or ContentSid when configured. Do not put secrets in the test report.
6. **Out of scope:** waitlist SMS (#579), SMS win-back (#592). Waitlist WhatsApp notify still uses free-form Body on the same credential resolver (not the reservation ContentSid).

## Test report

1. **Date/time (UTC):** 2026-12-13T23:19:22Z start; finished ~2026-12-13T23:20:50Z. Log window: `docker logs --since 2026-12-13T23:19:00Z`.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` (amvara3-style host publish `127.0.0.1:14202`); `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `e0c0792b7`.
3. **What was tested:** pytest WhatsApp reminder suite; migration `20261213204500_tenant_whatsapp_twilio`; Settings → Email WhatsApp Twilio UI; empty-token save does not wipe; book CTA vs Contact WhatsApp; docs/handbook gate. Live Twilio sandbox skipped (optional).
4. **Results:**
   - pytest `test_whatsapp_reminder.py`: **PASS** - `9 passed` in 1.79s (ContentSid vs Body, tenant/platform creds, no token leak).
   - Migration check: **PASS** - `20261213204500_tenant_whatsapp_twilio` listed `status: applied`; DB up to date through `20261213223000`.
   - UI WhatsApp fields (Settings → Email): **PASS** - `#whatsapp_content_sid`, `#whatsapp_twilio_account_sid`, `#whatsapp_twilio_auth_token`, `#whatsapp_twilio_from` and title "WhatsApp reminders (Twilio)" visible after login.
   - Empty token save does not wipe: **PASS** - PUT token then PUT `whatsapp_twilio_auth_token: ""`; `whatsapp_twilio_auth_token_set` stayed true; raw token never returned.
   - Book-page Contact WhatsApp (not Twilio): **PASS** - tenant contact `whatsapp` empty → no `wa.me` CTA on `/book/1` (no Twilio-based CTA invented).
   - Docs gate (`docs/0024-whatsapp-reminder-notes.md`): **PASS** - ContentSid, per-tenant fallback, view/cancel URL in status + operator checklist.
   - Handbook Email (en/es): **PASS** - optional restaurant Twilio vs platform sender documented; book CTA called out as Contact number.
   - Contrast (UI smoke): **PASS** - WhatsApp ContentSid input computed `color` differs from `backgroundColor` (no colour-theme change in this slice).
   - Live Twilio: **SKIP** - optional per Testing instructions.
5. **Overall:** **PASS**
6. **Product owner feedback:** First slice is ready: Meta template ContentSid and optional per-tenant Twilio are wired with safe write-only token handling, and staff reminders can carry the public view/cancel link without depending on email. Operators still need a Meta-approved template (or sandbox) for production-quality outbound WhatsApp; the book-page Contact CTA remains correctly separate from Twilio reminder credentials.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/settings
   3. http://127.0.0.1:14202/book/1
8. **Relevant log excerpts:**
```
pos-front: no error/TS/NG lines in window
pos-back:
POST /token?tenant_id=1 HTTP/1.1" 200 OK
GET /tenant/settings HTTP/1.1" 200 OK
PUT /tenant/settings HTTP/1.1" 200 OK
PUT /tenant/settings HTTP/1.1" 200 OK
pytest: 9 passed, 2 warnings in 1.79s
migrate --check: 20261213204500_tenant_whatsapp_twilio ... status: applied
```
Note: demo tenant 1 may retain `whatsapp_twilio_auth_token_set=true` from the wipe probe (dummy value only; incomplete triple still falls back to platform Twilio for sends). No secrets recorded here.

