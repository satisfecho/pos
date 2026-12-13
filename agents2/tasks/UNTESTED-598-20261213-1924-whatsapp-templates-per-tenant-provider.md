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
