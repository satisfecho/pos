# Waiter floor: add to waitlist + show queue inside Reservations (simple notify prefs)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/551
- **551**

## Problem / goal
On `/waiter`, when the floor is crowded, waiters need **one-tap Add to waitlist**, a short guest form (name, party, phone and/or email, WhatsApp/email notify prefs), and the **active waitlist shown inside the Reservations rail** next to upcoming bookings - without leaving for `/reservations` unless they want the full tab.

Reuse existing waitlist APIs and product in `docs/0011-table-reservation-user-guide.md`. Floor design: `docs/0116-waiter-floor-design.md`. Related: reservations panel #521 / #550; epic #519.

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- In the Reservations rail (or one clear always-visible control): **Add to waitlist** mini form → staff `POST /waiting-list`; toast + refresh list.
- Require name + party size + at least one of phone/email; notify checkboxes WhatsApp and/or Email (disable WhatsApp without phone; Email without email).
- Extend `waiting_list_entry` / create DTO with optional email + notify channel flags if missing; prefer public join form parity when cheap.
- Show compact waitlist under upcoming bookings: name, party, wait time, channels, status; quick **Notify** / **Seat** when already supported. Empty state stays one-line (align with #550).
- Notify: reuse staff mark-notified + WhatsApp/email when tenant configured; clear error if channel not configured (no silent fail).
- Out of scope: SMS paging product, multi-day host calendar, public waitlist token page, replacing `/reservations` Waitlist tab.
- Update `docs/0116` + `docs/0011`; i18n; smoke `test:waiter-floor` and/or waiting-list paths.
- Condense product intent only; do not paste untrusted issue payloads or secrets into code/docs.
