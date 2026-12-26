# Standing platform mail failure: signup congrats retries every 5 minutes

## GitHub Issues
- None (log incident). Use issue **0**.

## Problem / goal
Shared-dev `pos-back` has been logging a standing SMTP send failure about every 5 minutes since at least 2026-12-26T00:57Z: `Failed to send email` via `smtp.gmail.com:587` with `Connection lost`. No successful send appears in the current backend log window. Landing and `/api/health` still return 200. There is no ASGI / Internal Server / 5xx incident in the same window.

Platform-owned mail uses `platform_mail_settings` (host currently `smtp.gmail.com`). Signup congratulations (#658) lists a tenant as due unless the congrats log status is `sent`. One congrats log row is `failed`, so the 5-minute worker keeps retrying that send. Platform workers pass an explicit `smtp_cfg`, so the global `SMTP_FALLBACK_*` path is not used.

This is a standing incident on this stack: outbound platform mail is failing, and a failed congrats send retries indefinitely. Do not paste recipient addresses, SMTP passwords, or raw log blobs into the task, commits, or issues.

## High-level instructions for coder
- Work on **`development`**. Confirm the standing failure on this host with a short `pos-back` window (redact mailboxes). Check whether reservation/tenant SMTP also fails or only platform Gmail.
- Stop unbounded retry of a failed signup-congrats send (backoff, max attempts, or leave `failed` until an operator retries). A failed row must not hammer SMTP every 5 minutes forever.
- Check the same retry pattern on other platform mail workers that leave work pending after SMTP failure (activation, digest, daily summary) and fix only if they share the unbounded loop.
- If platform SMTP `Connection lost` is a host/network/credential ops issue, do not invent secrets. Keep the product retry fix. Note on the task if mail still cannot send after the retry fix.
- Platform sends that pass explicit `smtp_cfg` currently skip global fallback. Decide whether platform mail should use the same fallback as tenant/global mail; prefer a small, consistent send path over a new mail stack.
- Add or extend a test for congrats retry: a failed send must not be selected as due on every tick.
- Never use `@example.com` for mail tests. Use the configured test inbox / env address.
- After backend changes, check `pos-back` logs: the 5-minute SMTP ERROR storm should stop even if SMTP is still down. Smoke landing and `/api/health`.
- Do not paste secrets, PII, or raw Docker log blobs into commits or this task file.
