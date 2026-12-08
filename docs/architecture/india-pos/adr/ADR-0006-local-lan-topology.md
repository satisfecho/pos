# ADR-0006 - Local LAN deployment topology

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `DEPLOYMENT_ARCHITECTURE.md`, `SYSTEM_ARCHITECTURE.md`

## Context

The existing stack is designed for a cloud host: HAProxy terminates public TLS, the frontend is served by nginx, the backend and database run as containers, and printing depends on an agent that polls over HTTPS. A restaurant that owns a server on its LAN needs the same features without Internet, without a public certificate authority, and without a vendor on site.

## Decision

1. One server host runs the full container stack: PostgreSQL, Redis, backend, frontend assets, WebSocket bridge, and HAProxy.
2. A local certificate authority issues a certificate for the server's LAN hostname, trusted by managed terminals.
3. The application refuses to start in production mode with default secrets.
4. A first-run bootstrap token printed to the server console gates the onboarding wizard.
5. Startup order is database, cache, migrations, backend, bridge, frontend, edge. The app never serves before migrations complete.
6. Printing can be delivered directly from the server to LAN printers, with the polling agent as a fallback.
7. Backups run locally, encrypted, with optional offsite copy to customer-owned storage.
8. Updates are applied from a signed offline bundle with a documented rollback.
9. The same images and migrations run in the customer-cloud model; only configuration differs.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Cloud-only | Fails the core requirement and the offline promise |
| Two-server high availability for the pilot | Cost and complexity exceed the value for one restaurant |
| Desktop application with embedded database | Loses the existing web stack, printing queue, and multi-terminal model |
| Plain HTTP on the LAN | Drops secure cookies and exposes credentials to any LAN device |
| Public certificate via DNS challenge | Many restaurants have no domain or controlled DNS |

## Consequences

Positive:

- Full function without Internet.
- One installable artifact for both deployment models.
- Clear failure boundaries.

Negative:

- The server host and its power are single points of failure.
- Local certificate installation adds onboarding steps.
- Offline updates require a process discipline.

## Enforcement

- Cold-start isolation test before pilot.
- Startup gate test for default secrets.
- Restore drill and offline update drill before pilot.
