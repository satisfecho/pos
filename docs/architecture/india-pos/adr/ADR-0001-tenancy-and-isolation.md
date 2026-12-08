# ADR-0001 - Tenancy and isolation model

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `DATA_MODEL_DESIGN.md`, `SECURITY_THREAT_MODEL.md`

## Context

The upstream product is multi-tenant SaaS. The India product is sold as one restaurant per installation. The codebase has 50 tenant-scoped tables, tenant filters throughout the API, and no PostgreSQL row-level security. A full de-tenancy rewrite would touch nearly every query and every test, create a large divergence from upstream, and add risk with no pilot benefit.

## Decision

1. Keep the `tenant` row as the isolation root. One active tenant per installation.
2. Keep application-level tenant scoping through `TenantMixin` and explicit `tenant_id` filters.
3. Do not introduce PostgreSQL row-level security in the pilot.
4. Add automated cross-tenant contract tests for every tenant-scoped endpoint.
5. Hide multi-tenant SaaS surfaces (signup, platform operator, cross-tenant admin) in the India build.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Remove `tenant_id` entirely | Massive rewrite, high regression risk, breaks upstream merges |
| Introduce RLS immediately | Requires careful session variable handling with the existing connection pool, and a mistake causes data leaks or outages; needs its own project |
| Separate database per tenant | Already effectively one tenant; adds operational complexity for no gain |

## Consequences

Positive:

- Minimal divergence from upstream, so security fixes merge cleanly.
- Existing tests and permission checks keep working.
- Onboarding and backup are simpler with one database.

Negative:

- Application bugs can still cross tenant boundaries if a filter is missed.
- Defense in depth is weaker than RLS.
- The model carries unused multi-tenant complexity.

## Follow-up

- Contract test harness in M11.
- Re-evaluate RLS for `order`, `order_payment`, `gst_document`, and `user` after the pilot, as a separate ADR.
