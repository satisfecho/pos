# Why password-reset confirm 500 was not caught by the agent

Date: 2026-11-30

## What failed

After `PUBLIC_APP_BASE_URL` was set on amvara9, `POST /password-reset/confirm` returned **500**. SlowAPI required a `response: Response` argument on the rate-limited sync handler. The UI showed a generic “reset failed”.

## Why it showed up today

1. **Earlier:** `PUBLIC_APP_BASE_URL` was empty. Request returned **503** (“public app URL is not configured”). Clients never reached **confirm**, so the SlowAPI bug stayed latent.
2. **Today:** Request started working (email sent). Confirm was exercised and the latent 500 appeared.
3. Same SlowAPI class was already fixed for payment intents (**#425**, 2026-10). Password-reset confirm was a leftover footgun.

## Why the log-review agent did not raise it first

- **001** reads **local** Docker logs on the host that runs the loop (`pos-back`, `pos-front`, …).
- amvara9 runs the loop and **did** see log heuristics (`G001_LOG_SIGNALS=1`).
- Default **`AGENT_001_LOCAL_LOG_REVIEWER=1`**: when the GitHub FEAT queue is empty, **001 skips `cursor-agent`** and does **not** open a NEW/FEAT issue from logs alone. Stamps show `001 local (no cursor-agent)` with **NEW: 0**.
- So production ASGI 500 lines can sit in Docker logs without a GitHub issue until a human hits the flow.

## Follow-up

Tracking issue: [#477](https://github.com/satisfecho/pos/issues/477) — production log incidents with ASGI / Internal Server should not be silently skipped on the production host.
