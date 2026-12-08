# ADR-0007 - Licensing and commercial distribution

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `SECURITY_THREAT_MODEL.md`, `IMPLEMENTATION_ROADMAP.md`

## Context

The repository is licensed AGPL-3.0 (`LICENSE`). The product will be sold commercially as a fork, installed on customer premises, and possibly offered as a network service. AGPL requires that users interacting with the software over a network are offered the corresponding source.

## Decision

1. Distribute the fork under AGPL-3.0 without additional restrictions.
2. Publish the complete corresponding source for every released version, including build inputs and modifications.
3. Provide a visible source-code link in the product and in owner settings.
4. Ship license texts and third-party notices with the product and installer.
5. Maintain a per-release changes file describing modifications.
6. Keep the product name and logo separate from the code license and clear trademarks independently.
7. Do not add terms that restrict AGPL rights, including in support contracts.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Proprietary relicensing | Not permitted without contributor agreements that do not exist |
| Source-available but restricted | Violates AGPL |
| Delayed source publication | Violates AGPL network-use obligation |
| No commercial model | Not a business |

## Consequences

Positive:

- Commercial distribution is compatible with the license.
- Customers gain auditability, which is a selling point for customer-owned infrastructure.

Negative:

- Competitors may reuse the code.
- Release engineering must include source publication and notices.
- Trademark and brand value carry the commercial differentiation, not code secrecy.

## Enforcement

- Release checklist includes source offer verification.
- CI license scan for new dependencies.
- Legal review of offer wording before launch.
