# True offline card capture (#458)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/458
- **458**

## Status
- **Blocked - waiting for human:** `docs/0063-offline-capable-client.md` rejects storing card data and rejects offline fiscal numbering. #458 asks to work on that slice and invites questions. This is a compliance hard gate, not a settings choice.
- Do **not** rename this file to **WIP** and do **not** ship code until a human replies on #458 with a decision.
- **Waiting notice posted:** 2026-11-29T17:33:16Z

## Problem / goal
Staff can already queue a **deferred card intent** and take payment after reconnect (#333). Cash offline sync is shipped (#319). #458 asks to go further: true offline card capture, and the roadmap line also mentions offline fiscal numbering.

Accepted policy in `docs/0063-offline-capable-client.md` and `docs/0032-github-issues-roadmap.md`:

- Never store PAN, CVV, or track data on the device, in the offline queue, in the database, or in logs.
- Stripe/Revolut PaymentIntents and certified terminals need connectivity. A provider-certified terminal offline mode is only in scope if product and compliance explicitly require it.
- Fiscal / VeriFactu stays online-only after payment. Do not allocate a fiscal series while offline.

## High-level instructions for coder
- Read #458, `docs/0063-offline-capable-client.md`, and the closed deferred-card / cash-sync work (#333, #319). Keep the current deferred-card and cash paths working.
- Do not implement local cardholder-data capture. Do not add offline fiscal numbering.
- This is a hard gate (compliance, and likely a paid terminal vendor). Follow **Blocked - waiting for human** in `agents2/010-feature-coder.md`:
  - Post **one** short comment on #458, then stop.
  - Ask the human to pick one:
    1. Keep deferred card (pay after reconnect). No new capture code.
    2. Name a provider-certified terminal offline SDK and confirm compliance review allows it with **no** cardholder data stored on the device. Implementation starts only after that reply.
    3. Confirm offline fiscal numbering stays rejected.
  - Record `**Waiting notice posted:** <UTC ISO>` under **## Status**.
- If **Waiting notice posted** is already set, do not comment again.
- Work stays on **`development`**. Do not promote to **`master`** for this gate.
