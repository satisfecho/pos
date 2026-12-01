# True offline card capture (#458)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/458
- **458**

## Status
- **REJECTED** - human decision on #458 (2026-11-29): keep deferred card only; no true offline card capture; no provider Terminal SDK from this issue; offline fiscal numbering stays rejected.
- **Rejected at:** 2026-11-29T17:45:40Z
- **Waiting notice posted:** 2026-11-29T17:33:16Z
- Docs updated: `ROADMAP.md`, `docs/0032-github-issues-roadmap.md`, `docs/0063-offline-capable-client.md`, `CHANGELOG.md`.

## Problem / goal
Staff can already queue a **deferred card intent** and take payment after reconnect (#333). Cash offline sync is shipped (#319). #458 asked to go further: true offline card capture, and offline fiscal numbering.

Accepted policy in `docs/0063-offline-capable-client.md` and `docs/0018-verifactu-fiscal-invoicing.md` (confirmed #458):

- Never store PAN, CVV, or track data on the device, in the offline queue, in the database, or in logs.
- Keep deferred card (pay after reconnect). No new capture code.
- Fiscal / VeriFactu stays online-only after payment.

## High-level instructions for coder
- No implementation for this slice. Do not add local cardholder-data capture. Do not add offline fiscal numbering.
- Keep existing cash offline + deferred-card paths.
- Work stays on **`development`**. Do not promote to **`master`** for this gate.
