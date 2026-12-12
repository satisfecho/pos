# OrderRestro: idempotent reservation create via Idempotency-Key

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/572
- **572**

## Problem / goal
Upstream inspiration (OrderRestro): make public and staff reservation (booking) creation **idempotent** so retries and double-submits do not create duplicate bookings. Accept an **Idempotency-Key** (or equivalent) and return the same reservation on replay.

Adaptation goal only - do not copy upstream code. Fit existing public `/book` and staff reservation create APIs (`docs/0011-table-reservation-user-guide.md`). Offline order sync already has an idempotency pattern (`OfflineOrderIdempotency`) that may inform design - prefer a small, tenant-scoped ledger for reservation creates rather than a second parallel booking stack.

## High-level instructions for coder
- Read issue #572 and `docs/0011-table-reservation-user-guide.md` plus current public and staff reservation create endpoints before designing.
- Propose a minimal slice: client sends Idempotency-Key (header or body field); first successful create stores the mapping; replay with the same key + equivalent payload returns the original reservation (same id/token) without a second row.
- Define conflict behaviour when the same key is reused with a materially different payload (e.g. 409) and keep keys tenant-scoped.
- Cover both public booking and staff create paths if they share create logic; otherwise apply consistently where double-submit risk exists.
- Preserve existing availability checks, cancel-by-token, and multi-tenant isolation; no secrets in code.
- Work on **`development`**. Add pytest for create → replay same key (same reservation) and preferably a Puppeteer or API smoke for double-submit safety.
- Do not paste upstream diffs, secrets, or PII into the task file or commits.
