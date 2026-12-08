# ADR-0004 - Offline scope

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `OFFLINE_ARCHITECTURE.md`, `DEPLOYMENT_ARCHITECTURE.md`

## Context

Two different failure modes are often conflated:

1. The Internet link is down, but the restaurant's local server is up.
2. The local server is down or unreachable from a terminal.

The current implementation only addresses the second, narrowly: a browser queue for takeaway cash or deferred card, an IndexedDB menu cache, and an idempotent sync endpoint. The commercial promise for India is the first: billing must continue on the LAN with no WAN.

## Decision

1. **LAN-authoritative operation is the primary offline guarantee.** The server runs on site. Billing, KOT, settlement in cash or terminal, GST invoicing, printing, inventory, and day close work with WAN down.
2. **The browser queue is a secondary fallback** for when the local server itself is unreachable. It stays limited to new orders, not edits to existing orders, and keeps the existing idempotency ledger.
3. **No client-side invoice numbering.** Documents are issued only by the server.
4. **Capabilities are explicit.** The server publishes which payment methods and integrations are usable; the UI disables what cannot be honored.
5. **Time and price authority is the server.** Devices never decide amounts or business dates.
6. **No field-level merge.** Offline devices create new orders; they do not edit shared state.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Cloud-first with a stronger browser queue | Cannot print KOT reliably, cannot issue legal numbers safely, and does not match customer-owned infrastructure |
| Full offline-first with CRDTs | Enormous complexity for a single-site restaurant |
| Service worker as the only offline story | Cannot survive a browser storage clear and cannot run background jobs |
| No offline support | Fails the core requirement |

## Consequences

Positive:

- The offline promise is achievable with the existing stack.
- Most offline behavior becomes a deployment property, not a new sync engine.
- Testable requirements are clear.

Negative:

- Requires a local server, UPS, and LAN discipline.
- Two offline tiers must be documented and trained.
- The browser queue remains a known data-loss risk on device wipe.

## Enforcement

- OF-01 to OF-12 in `OFFLINE_ARCHITECTURE.md` become automated or scripted tests.
- The UI must show the current tier at all times.
