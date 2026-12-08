# Architecture Decision Records - India POS

Architectural decisions for the India POS fork. Each ADR records context, the decision, rejected alternatives, and consequences.

| ADR | Title | Status |
|-----|-------|--------|
| [ADR-0001](ADR-0001-tenancy-and-isolation.md) | Tenancy and isolation model | Accepted |
| [ADR-0002](ADR-0002-gst-domain-boundary.md) | India GST domain boundary | Accepted |
| [ADR-0003](ADR-0003-payment-provider-abstraction.md) | Payment provider abstraction | Accepted |
| [ADR-0004](ADR-0004-offline-scope.md) | Offline scope | Accepted |
| [ADR-0005](ADR-0005-branding-centralization.md) | Branding centralization | Accepted |
| [ADR-0006](ADR-0006-local-lan-topology.md) | Local LAN deployment topology | Accepted |
| [ADR-0007](ADR-0007-licensing-and-distribution.md) | Licensing and commercial distribution | Accepted |
| [ADR-0008](ADR-0008-money-precision-and-currency.md) | Money precision and currency | Accepted; point 4 superseded by ADR-0011 |
| [ADR-0009](ADR-0009-printing-and-hardware.md) | Printing and hardware delivery | Accepted |
| [ADR-0010](ADR-0010-locale-strategy.md) | Locale strategy | Accepted |
| [ADR-0011](ADR-0011-gst-rate-storage-and-rounding.md) | GST rate storage and rounding | Accepted; supersedes ADR-0008 point 4 |

## Conventions

- One decision per file, immutable once accepted.
- A changed decision gets a new ADR that supersedes the old one, with a link both ways.
- Every ADR names the documents and milestones it affects.
- Open questions that could invalidate a decision are listed in the parent document, not hidden.
