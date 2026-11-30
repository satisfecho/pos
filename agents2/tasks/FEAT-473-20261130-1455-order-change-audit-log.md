# Order change audit log (pay, unmark, delete, edits)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/473
- **473**

## Problem / goal
Provide a tenant-visible audit trail for material order changes: mark paid / unmark paid, payment legs, soft-delete, item cancel/remove, and significant edits after send-to-kitchen. Managers need to see who changed cash-relevant state; existing partial audit is incomplete for staff review.

## High-level instructions for coder
- Design append-only (or equivalent) audit events scoped by tenant + order.
- Capture at least: actor user id, action, timestamp, and a short before/after or payload summary (no secrets / minimal PII).
- Staff UI for owner/admin: view audit for one order and/or filter by date.
- Soft-delete and unmark-paid must always write an event when those actions succeed.
- Docs + pytest for event creation on the critical paths.
- Complements cash-control permission work (unmark-paid / soft-delete issues); keep scope to audit recording and staff visibility.
- Work on **`development`**.
