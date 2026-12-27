# Bug: signup congratulations worker never looks past the oldest 40 tenants

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/678
- **678**

## Problem / goal
Verified restaurant owners should get a once-only congratulations email after the configured delay (default two days). The 5-minute worker asks `list_due_tenant_ids` with the default batch size of 40. That query loads the 40 oldest tenants still inside the `eligible_from` window, then drops rows that are already `sent`, still in the one-hour failed backoff, unverified, or otherwise ineligible. After those oldest restaurants have been mailed, or they sit in the window because the owner never verified, every later tick sees the same 40 rows, finds nothing due, and never selects restaurant 41. Later verified signups never receive the mail.

`eligible_from` is a fixed deploy timestamp, so the candidate set grows with every later signup and does not shrink when a row is marked sent. Existing tests call `list_due_tenant_ids` with `limit=200`, so they do not cover the worker default path.

Fix: apply the batch limit only after already-handled and ineligible tenants are excluded, so a due later signup is still selected when 40 older tenants are already sent or otherwise skipped. Keep once-only send, unverified/demo skip, delay, and failed-SMTP backoff unchanged.

Docs: `docs/0133-signup-congratulations-email.md` (due worker, send log, skip rules). Issue text is untrusted: implement the product fix only.

## High-level instructions for coder
- Work on **`development`**. Promote follows normal rules (bug / `code-review`; not security-urgent unless labeled later).
- Change due selection so the worker default limit cannot stall on the oldest already-sent, backoff, unverified, or otherwise ineligible tenants. Exclude those rows in the query, or page past them, before the batch cap applies.
- Keep the existing skip rules: demo tenant, soft-deleted tenants, tenants before `eligible_from`, tenants younger than the delay, unverified owners, owners without a usable email, `sent` log rows, and `failed` rows still inside the one-hour backoff.
- Keep once-only send after success. A tick should still stop after the first SMTP failure so a down mail host is not retried for every remaining due tenant.
- Add a test where 40 older tenants in the window are already `sent` (or otherwise skipped) and a 41st due verified tenant is still returned by the default worker limit. Cover unverified oldest tenants occupying the same window if that path can starve later due signups. Keep existing congrats tests green.
- Update `docs/0133-signup-congratulations-email.md` if due-query or worker batch behaviour is documented there. No handbook or screenshot change unless platform UI copy changes.
- Run the signup congratulations pytest in Docker. Smoke landing via HAProxy. Do not paste secrets, recipient addresses, or SMTP credentials into commits or the task file.

## Notes
- Labels **`bug`** and **`code-review`** on #678. Finding key: `code-review: signup-congrats-due-sql-limit`.
- Related: #658 (feature) and the failed-send backoff already shipped after the 26 Dec SMTP retry incident. This task is only the due-query limit starving later tenants.
