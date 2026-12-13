# WhatsApp: Meta-approved templates and per-tenant provider

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/598
- **598**

## Problem / goal
Reservation WhatsApp reminders already send via global Twilio (`docs/0024-whatsapp-reminder-notes.md`). Gaps: no Meta-approved template / `ContentSid`, credentials are platform-only, and the WhatsApp body does not include the public view/cancel link that email already has.

First slice: support an approved template id from tenant or env, optional per-tenant WhatsApp credentials with fallback to platform Twilio, and include the view/cancel URL when a public reservation token exists.

Work on **`development`**. Do not commit Twilio tokens or WhatsApp secrets. Out of scope: SMS win-back (#592), waitlist SMS paging (#579).

## High-level instructions for coder
- Wire Twilio `ContentSid` (or equivalent template id) from tenant settings and/or env so production can send a Meta-approved template instead of a free-form `Body`.
- Allow optional per-tenant WhatsApp provider credentials in encrypted/settings storage; if unset, keep using platform `TWILIO_*`.
- When the reservation has a public token and `PUBLIC_APP_BASE_URL`, include the same view/cancel link used in email (`docs/0024`).
- Keep staff **Send reminder** and the reminder heartbeat on one send path. Do not confuse book-page `wa.me` CTA with Twilio send.
- Update `docs/0024-whatsapp-reminder-notes.md` operator checklist. Add tests that do not call live Twilio with real secrets.
