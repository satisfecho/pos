---
## Closing summary (TOP)

- **What happened:** Shared-dev `pos-back` logged a standing platform Gmail `Connection lost` about every 5 minutes because a failed signup-congrats row stayed due on every worker tick.
- **What was done:** Failed congrats sends now wait about one hour before retry; a tick stops after the first SMTP failure; activation and daily summary use a similar cooldown; platform sends can fall back to global SMTP then `SMTP_FALLBACK_*`.
- **What was tested:** Tester PASS — 30 pytest cases; failed congrats not due on the next tick; platform fallback and tenant skip-fallback; 5-minute SMTP ERROR storm stopped after 18:35Z; landing and `/api/health` returned 200.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Gmail `Connection lost` on `smtp.gmail.com:587` is an ops note for the platform host; product mail left via global fallback.
- **Closed at (UTC):** 2026-12-26 18:47
---

# Standing platform mail failure: signup congrats retries every 5 minutes

## GitHub Issues
- None (log incident). Use issue **0**.

## Status
- **WIP** implemented; ready for tester.
- **Delivery:** complete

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

## Implementation notes
- Confirmed on this host: every SMTP ERROR in the recent `pos-back` window was `smtp.gmail.com:587` (`Connection lost`). Global primary is `mail.km0digital.com:587`. No tenant SMTP users are configured. Failures were platform Gmail only.
- Signup congrats: a `failed` log row is not due until one hour after `updated_at`. After backoff it remains retryable. A tick stops after the first SMTP failure.
- Feature digest already marks recipients `failed` (no unbounded pending loop). Activation and daily summary left work pending and would retry every 5 minutes when enabled; they now wait about one hour after a full SMTP failure (in-process cooldown). On this stack activation and daily summary were off, with no pending events.
- Platform `send_email(..., platform_fallback=True)` tries platform SMTP, then global primary when the host differs, then `SMTP_FALLBACK_*`. Tenant SMTP snapshots still skip that chain.
- After reload, platform Gmail still failed, then the congrats send succeeded via global `mail.km0digital.com:587`. The congrats log row is `sent`. No further SMTP ERROR on the following 5-minute ticks. Gmail `Connection lost` remains an ops issue for the platform host; product mail can leave via global SMTP.
- Pytest: `test_signup_congrats.py`, `test_smtp_fallback.py`, `test_platform_activation.py` (30 passed). Landing `/` and `/api/health` returned 200.

## Testing instructions

### What to verify
- A failed signup-congrats send is **not** selected as due on the next worker tick.
- After the one-hour backoff, the same failed row is due again (unless it later becomes `sent`).
- Platform mail that passes explicit SMTP can fall back to global primary SMTP (and then `SMTP_FALLBACK_*`) when the platform host fails.
- Tenant SMTP still does not use global fallback.
- The 5-minute `Failed to send email` storm on `pos-back` stays stopped.
- Landing and `/api/health` still return 200.

### How to test
Compose on this shared-dev host:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml exec -T back python3 -m pytest /app/tests/test_signup_congrats.py /app/tests/test_smtp_fallback.py /app/tests/test_platform_activation.py -q --tb=short
```

App smoke (`BASE_URL=http://127.0.0.1:14202` on this host):

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/api/health
```

Logs (redact mailboxes; do not paste raw blobs into the task):

```bash
docker logs --since 15m pos-back 2>&1 | grep -E "Failed to send email|Email sent successfully|Signup congratulations"
```

Optional Puppeteer landing check when Chrome is available: `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version` from `front/` (`docs/testing.md`).

### Pass/fail criteria
- **Pass:** pytest files above succeed; `test_failed_smtp_is_not_due_on_every_tick` is present and green; landing and `/api/health` are 200; `pos-back` does not log a new platform SMTP ERROR about every 5 minutes for the same congrats retry. A Gmail `Connection lost` on a later backoff retry is acceptable if fallback then succeeds or the row stays `failed` without another attempt for about an hour.
- **Fail:** a `failed` congrats row is due again on the next 5-minute tick; platform sends still skip global fallback; tenant SMTP starts using global fallback; landing or health is not 200.

## Test report

1. **Date/time (UTC):** started 2026-12-26T18:44:01Z; finished 2026-12-26T18:46:37Z. Log window: `pos-back` 2026-12-26T18:32Z–18:46:22Z (pre-fix storm plus post-fix ticks).
2. **Environment:** shared-dev amvara3; `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development`.
3. **What was tested:** failed congrats not due on the next tick; one-hour backoff then due again; platform explicit SMTP falls back to global then `SMTP_FALLBACK_*`; tenant SMTP still skips global fallback; 5-minute SMTP ERROR storm stopped; landing and `/api/health` 200.
4. **Results:**
   - Failed congrats not due on next tick: **PASS** — `TestSignupCongratsDb.test_failed_smtp_is_not_due_on_every_tick` green; live congrats log stayed `sent` through the 18:40 and 18:45 UTC worker windows.
   - After one-hour backoff the failed row is due again: **PASS** — same pytest rewinds `updated_at` past `FAILED_RETRY_AFTER` and asserts the tenant is due.
   - Platform explicit SMTP falls back to global then `SMTP_FALLBACK_*`: **PASS** — `test_platform_smtp_cfg_falls_back_to_global_primary` green; in-container mock: platform host fail → global fail → `SMTP_FALLBACK_*` succeed. Live: Gmail `Connection lost` then `Email sent successfully` via fallback `mail.km0digital.com:587` at 18:35:04Z.
   - Tenant SMTP still skips global fallback: **PASS** — `test_send_email_skips_fallback_for_tenant_smtp` and `test_explicit_smtp_cfg_skips_fallback_without_platform_flag` green (one SMTP attempt, send returns false).
   - 5-minute `Failed to send email` storm stopped: **PASS** — before the fix, Gmail `Connection lost` about every 5 minutes (17:53–18:32Z). After 18:35:05Z, **0** `Failed to send email` lines through 18:46:22Z. Congrats row `status=sent` at 18:35:04Z.
   - Landing and `/api/health` 200: **PASS** — both returned 200 at 18:44Z and again at 18:46Z.
   - Pytest suite: **PASS** — `test_signup_congrats.py`, `test_smtp_fallback.py`, `test_platform_activation.py`: 30 passed.
   - Optional Puppeteer landing: **N/A** — host has Chromium but no Node/npm; `pos-front` has Node but no Chrome binary. Required curl smoke passed.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Signup congratulations no longer retries a failed platform Gmail send every five minutes. On this host the pending congrats mail left through global SMTP after Gmail `Connection lost`, and the backend stayed quiet across the following 5-minute ticks. Gmail `Connection lost` on `smtp.gmail.com:587` is still an ops issue for the platform mail host; product mail can leave via the global fallback path.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/api/health`
9. **Relevant log excerpts (last section):**
   - `2026-12-26 18:32:42` `Failed to send email` via `smtp.gmail.com:587`: `Connection lost` (last pre-fix 5-minute retry)
   - `2026-12-26 18:35:03` `Failed to send email` via `smtp.gmail.com:587`: `Connection lost`
   - `2026-12-26 18:35:04` `Email sent successfully` via fallback `mail.km0digital.com:587`
   - `2026-12-26 18:35:04` `Signup congratulations worker: sent 1 mail(s) this tick`
   - After `2026-12-26 18:35:05Z` through `18:46:22Z`: no `Failed to send email` lines; congrats log `sent`
