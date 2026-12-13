# SMS marketing win-back (#592)

**Status:** first slice shipped (Twilio SMS + consent + one win-back trigger)

Guest feedback, newsletter, and post-visit thank-you email already exist. This slice adds **SMS** (not waitlist paging #579, not Meta WhatsApp templates #598) with consent / unsubscribe and **one** automated trigger.

## Product choice (this slice)

| Decision | Choice | Why |
|----------|--------|-----|
| Provider | **Twilio SMS** | Already used for WhatsApp reminders (`TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN`); no new vendor signup. |
| Trigger | **Win-back after N days without visit/order** | Birthday capture already ships without outbound automation ([0067](0067-guest-birthday.md)); win-back was the open ROADMAP leftover. |
| Default | All tenant toggles **off** | Marketing SMS is opt-in for restaurants and guests. |

Out of scope here: birthday SMS series, segmentation UI, Google reviews API, replacing the manual newsletter ([0079](0079-newsletter.md)).

## Configuration

| Layer | Keys |
|-------|------|
| Platform env | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, **`TWILIO_SMS_FROM`** (E.164 SMS number; distinct from `TWILIO_WHATSAPP_FROM`) |
| Tenant Settings → Reservations | `sms_marketing_enabled`, `sms_win_back_enabled`, `sms_win_back_days` (default **60**, clamped 14-365), `sms_consent_text`, optional `sms_twilio_from` |
| Credentials fallback | Complete tenant WhatsApp Twilio SID+token override platform; SMS From is tenant `sms_twilio_from` or `TWILIO_SMS_FROM` |

See `config.env.example`. Never commit live secrets.

## Consent and unsubscribe

1. When `sms_marketing_enabled` is on, public `/book` shows an SMS consent checkbox.
2. Opt-in upserts `sms_marketing_contact` (tenant + E.164 phone, opaque `unsubscribe_token`).
3. Win-back SMS includes a stop link: `GET /public/sms-marketing/unsubscribe/{token}` (HTML).
4. Unsubscribe sets `opted_in=false` for that tenant phone only.

## Win-back behaviour

- Heartbeat every **60 minutes** (`sms_win_back_heartbeat.py`); max **25** sends per tick.
- Eligible when tenant has marketing + win-back on, Twilio SMS configured, contact opted in, and last **finished reservation** or **paid/completed order** for that phone is at least `sms_win_back_days` ago.
- Guests who never finished a visit / paid order are not messaged.
- At most **one** SMS per quiet period after the last visit (`last_win_back_sent_at`).

## Implementation map

| Piece | Location |
|-------|----------|
| Send | `back/app/sms_service.py` |
| Consent / eligibility | `back/app/sms_marketing.py` |
| Public unsubscribe | `back/app/sms_marketing_routes.py` |
| Heartbeat | `back/app/sms_win_back_heartbeat.py` |
| Migration | `back/migrations/20261213220000_sms_marketing_win_back.sql` |
| Staff UI | Settings → Reservations (SMS marketing subsection) |
| Public UI | Book form consent checkbox |

## Related

- WhatsApp reminders: [0024](0024-whatsapp-reminder-notes.md)
- Newsletter: [0079](0079-newsletter.md)
- Guest feedback / thank-you email: [0064](0064-guest-feedback-analytics.md)
- Birthday capture (no outbound SMS yet): [0067](0067-guest-birthday.md)
- Roadmap leftover: [0032](0032-github-issues-roadmap.md), [0121](0121-deferred-product-backlog.md)
