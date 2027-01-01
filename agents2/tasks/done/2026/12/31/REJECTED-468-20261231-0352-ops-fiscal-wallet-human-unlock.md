# OPS: VeriFactu/TSE live + Wallet certs (human unlock)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/468
- **468**

## Status
- **REJECTED** - no human reply within 30 days after waiting notice (auto, 2026-12-31T03:52:25Z).
- **Rejected at:** 2026-12-31T03:52:25Z

## Problem / goal
Keep #468 as the **platform unlock checklist** (amvara9 Fiskaly / VeriFactu / TSE credentials, Wallet pass certs, `FISCAL_LIVE_UNLOCK`) after Redmine **#8539**. Product code paths and Settings locked/not-configured messaging are already shipped. Remaining work is **human ops**, not feature invention.

Human decisions already on the issue: priority **VeriFactu ES → Wallet → TSE DE**; tenant **1** first; platform holds vendor accounts; per-tenant enablement stays configurable.

Docs: `docs/0074-fiscal-certified-middleware.md` (Platform unlock runbook), `docs/0065-verifactu-production.md`, `docs/0066-club-loyalty.md`, `docs/0072` (TSE as linked from the issue).

## High-level instructions for coder
- **Stay parked** until a human replies on #468 that Redmine #8539 (or equivalent) is ready and/or amvara9 secrets are installed.
- Do **not** invent, commit, or paste credentials, private keys, or `.env` secrets.
- When unblocked: only verify Settings readiness / locked-vs-ready hints and docs still match live unlock; fix small messaging/docs gaps if unlock reveals them. Prefer config flags over hard-coding tenants.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled).
- If still waiting: leave this file as **FEAT**; do not rename to WIP.
