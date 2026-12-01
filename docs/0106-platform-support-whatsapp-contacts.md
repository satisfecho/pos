# Platform support WhatsApp contacts

Platform operators can store **multiple named WhatsApp numbers** (for example Yoel and Ralf). Staff see them as buttons on the dashboard **Need help?** section.

## Why not `.env`

Contact numbers are not secrets. Operators should edit them in the UI without a deploy. Keep bootstrap credentials (`PLATFORM_OPERATOR_EMAIL` / `PLATFORM_OPERATOR_PASSWORD`) in `config.env`.

## Operator UI

- Path: `/platform/settings`
- Add, reorder (list order), enable/disable, or remove contacts
- Cap: 10 contacts
- Numbers are normalized to E.164 (`DEFAULT_PHONE_COUNTRY` when the value has no `+`)

## Staff UI

Dashboard **Need help?** shows one button per enabled contact:

- Label: `WhatsApp: {name}`
- Link: `https://wa.me/{digits}` (same pattern as the public book page)

GitHub issue and discussion links stay as they are.

## API

| Method | Path | Who |
| --- | --- | --- |
| `GET` / `PUT` | `/platform/support-contacts` | Platform operator |
| `GET` | `/public/platform-support-contacts` | Public (enabled contacts only) |

`PUT` replaces the full list:

```json
{
  "contacts": [
    {"display_name": "Yoel", "whatsapp": "+34...", "sort_order": 0, "enabled": true},
    {"display_name": "Ralf", "whatsapp": "+49...", "sort_order": 1, "enabled": true}
  ]
}
```

## Related

- [0059-platform-operator-portal.md](0059-platform-operator-portal.md)
- [0100-owner-help-chat-options.md](0100-owner-help-chat-options.md) (human handoff)
