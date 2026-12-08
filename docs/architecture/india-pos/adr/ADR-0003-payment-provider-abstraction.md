# ADR-0003 - Payment provider abstraction

**Status:** Accepted for Phase 1
**Date:** 2026-12-08
**Related:** `PAYMENT_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`

## Context

The ledger already models partial payments correctly through `OrderPayment` and `OrderPaymentItem`, with server-authoritative due computation. Online providers are implemented as direct endpoint pairs for Stripe and Revolut, with provider secrets stored as plaintext tenant columns, no inbound webhooks, no refunds, and no reconciliation. India needs Razorpay, UPI, refunds, and settlement matching.

## Decision

1. Keep the ledger and all amount calculations unchanged.
2. Introduce a `PaymentProvider` protocol with create, fetch, refund, verify webhook, parse webhook, and list settlements.
3. Put Stripe, Revolut, Razorpay, and manual cash behind the protocol.
4. Store provider configuration in a new table with encrypted secrets.
5. Add a webhook pipeline with signature verification, event storage, and replay protection.
6. Add refund and settlement tables linked to ledger rows.
7. Support polling reconciliation for LAN-only installations without public reachability.

## Alternatives considered

| Alternative | Why rejected |
|-------------|--------------|
| Add Razorpay endpoints next to Stripe | Repeats logic, guarantees divergence, makes refunds and reconciliation per-provider code |
| Replace the ledger with a provider-first model | Destroys split bill and existing reports, changes money math, highest risk |
| Use a third-party payment orchestration SaaS | Adds a dependency and a data processor, contradicts customer-owned infrastructure |
| Webhook-only confirmation | LAN installations cannot receive webhooks |

## Consequences

Positive:

- One place for payment state, idempotency, and refunds.
- Provider swap or addition is contained.
- LAN and cloud both work.
- Secrets no longer sit in plaintext once migrated.

Negative:

- A wrapper layer must be proven equivalent for Stripe and Revolut before cutover.
- Two confirmation paths, webhook and polling, must agree.
- More tables and background jobs.

## Enforcement

- Amounts sent to providers are derived from `order_due_cents`, never from client input.
- Duplicate requests return the existing resource.
- Every refund creates a credit note when tax was charged.
- Provider secrets never appear in logs or API responses.
