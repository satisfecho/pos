# ADR-0009 - Printing and hardware delivery

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `DEPLOYMENT_ARCHITECTURE.md`, `UI_UX_SPECIFICATION.md`

## Context

The current printing design is a server-side job queue plus a headless agent that polls the backend over HTTPS and writes ESC/POS to a printer on TCP 9100. It works when the backend is in the cloud and the agent is on the restaurant LAN. It does not satisfy a LAN deployment where the backend is already on the same LAN and the WAN may be down, and printer addresses currently live in agent environment variables rather than tenant settings.

## Decision

1. Keep the server-side `PrintJob` queue as the single source of print work.
2. Add server-direct delivery: the backend dispatcher opens a TCP connection to the printer's LAN address and writes bytes.
3. Keep the polling agent as a supported fallback for hosts where direct reachability is not possible.
4. Move printer addresses and roles into tenant settings so the owner can configure them in the UI.
5. Add capability checks: paper width, code page, Devanagari support, cash drawer.
6. Keep browser print as a fallback for non-thermal documents and printer failure.
7. Add a visible queue with retry, failure reason, and reprint.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Agent-only, as today | Requires a separate agent host and WAN round trip; fails the LAN promise |
| Browser WebSocket bridge | Needs a local bridge install per terminal; less reliable for background KOT |
| Cloud print service | Contradicts customer-owned infrastructure and offline requirement |
| Direct browser to printer | No queue, no retry, no audit |

## Consequences

Positive:

- Printing works with WAN down.
- Owner-configurable printers.
- One queue for receipts and KOT.

Negative:

- The server must reach printers, which requires network configuration.
- Printer discovery is manual.
- Devanagari support depends on hardware.

## Enforcement

- Test print is mandatory in onboarding.
- A printer that cannot render Devanagari triggers a visible warning and an English fallback.
- Failed jobs are never silently dropped.
