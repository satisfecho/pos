# OPS: VeriFactu/TSE live + Wallet certs (#468)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/468
- **468**

## Status
- **FEAT** - ready for doc/Settings UX slice (secrets stay ops)
- **Waiting notice posted:** 2026-11-29T19:16:00Z
- **Human decisions posted:** 2026-11-29 - priority VeriFactu ES → Wallet → TSE DE; tenant 1 first; platform holds vendor accounts; per-tenant enablement stays configurable

## Problem / goal
Unlock live fiscal and Wallet for owners. Code is largely wired; credentials install is ops. App work: clearer Settings “not configured” / health messaging and runbook docs without secrets.

## High-level instructions for coder
- Read the **Decision (human)** on #468.
- Do **not** invent or commit credentials.
- Prefer configurable per-tenant enablement (test/live, unlock flags) - never auto-enable all tenants.
- In scope for agents: docs/runbook clarity + Settings status messaging when certs/unlock missing.
- Secret install on amvara9 is human ops after docs are clear.
- Work on **`development`**.
