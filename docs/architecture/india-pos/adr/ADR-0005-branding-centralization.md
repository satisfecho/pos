# ADR-0005 - Branding centralization

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `UI_UX_SPECIFICATION.md`

## Context

The upstream identity is spread across `front/src/index.html` metadata, hard-coded strings in components, a favicon with environment-specific behaviour, and roughly 192 frontend and 142 backend references to the upstream name. A mass rename is risky, was explicitly forbidden in Phase 1, and would create merge conflicts with upstream. At the same time, a commercial fork cannot ship with another company's name, logo, and canonical URLs.

## Decision

1. Introduce a single brand configuration module with typed fields for product identity, assets, palette, typography, legal entity, and feature flags.
2. Support both build-time injection and a runtime `/brand.json` override so an operator can change identity without rebuilding.
3. Consume the config through a `BrandService` for document title, meta tags, favicon, theme tokens, login, sidebar, and footer.
4. Self-host fonts; remove the Google Fonts import. Until UQ-02 confirms a redistribution licence, use the system font stack and bundle no font binary. The brand typography interface exists from M1 so a licensed font can be dropped in without a code change.
5. Keep tenant-level branding (`logo_filename`, `public_primary_color`, `public_background_color`) as a separate layer for guest-facing pages and receipts.
6. Do not mass-rename internal identifiers. Rename only user-visible strings and metadata.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Mass rename now | High risk, large diff, merge conflicts, forbidden in Phase 1 |
| Build-time only config | Resellers and restaurant groups cannot rebrand without a build |
| Runtime only config | Adds a fetch before first paint and a failure mode |
| Theme per tenant in database | Confuses product identity with restaurant identity |

## Consequences

Positive:

- One file controls identity.
- No upstream branding remains in the shipped UI.
- Offline LAN works because fonts are local.
- Feature flags remove irrelevant surfaces.

Negative:

- A build step or runtime fetch must be maintained.
- Internal code still contains upstream names, which is acceptable and documented.
- Brand assets need design and legal clearance.

## Enforcement

- A smoke test asserts that no upstream name appears in the login page, title, or footer.
- A test asserts no request to `fonts.googleapis.com`.
