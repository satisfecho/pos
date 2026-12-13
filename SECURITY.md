# Security policy

Report security issues in **Satisfecho POS** (`satisfecho/pos`) through **private** channels first. We use **coordinated disclosure**: we fix on `development`, ship a patch release to `master`, then publish a GitHub Security Advisory (GHSA) when that is useful.

Do **not** file a public GitHub issue for an unfixed vulnerability. Do **not** attach exploit PoCs, secrets, tokens, `.env` files, or customer PII.

## How to report

1. **Preferred:** GitHub private vulnerability reporting  
   https://github.com/satisfecho/pos/security/advisories/new
2. **Email:** ralf.roeber@amvara.de (same report content as below)

Include:

- Affected version (app version from the landing footer, or git tag)
- Short impact (who can do what they should not)
- Steps that stay **minimal** (no public write-up of a full exploit)
- Whether you want credit in the advisory

## What we promise

| Step | Target |
|------|--------|
| Acknowledge the report | Within **3 business days** |
| High or critical tenant / auth / payment bugs | Patch aim **14 days** after we confirm |
| Medium | Next regular release when practical |
| Publish GHSA | After a patched release is on `master` (or sooner if the issue is already public) |

We may ask for more detail. We may delay a public advisory if a silent patch is safer.

## Supported versions

| Line | Support |
|------|---------|
| Latest `2.3.x` on **`master`** (production / amvara9) | Yes |
| **`development`** (pre-release) | Yes for new findings |
| Older `2.x` tags | Best effort; we may ask you to retest on current `master` |

## In scope

- Authentication, session, 2FA, passkeys, password reset
- Multi-tenant isolation (IDOR), RBAC, provider / courier / platform / customer portals
- Payments (guest Stripe / Revolut, SaaS billing webhooks)
- Public surfaces (menu, book, waitlist, delivery, uploads, custom Host / BYOD)
- Secret handling, injection, SSRF, unsafe file serve

Architecture notes (not a pentest): [docs/SECURITY-REVIEW.md](docs/SECURITY-REVIEW.md).

## Out of scope (unless they prove a real bypass)

- Volume / rate-limit DoS without an auth or tenant bypass
- Findings that only affect local demo data with known demo passwords
- Issues that need physical access to a POS device
- Social engineering of restaurant staff

## Internal process

Agent **001** turns open GHSA records into labeled `security` issues and `FEAT-` tasks. After tester **PASS** and closer **CLOSED**, loop **009** may promote `development` to `master` sooner for `security` / `production-urgent` (night window still applies). Weekly agent **016** (security police) hunts regressions; it must **not** paste exploit steps into public issues. See [docs/0114-security-program.md](docs/0114-security-program.md) and [docs/agent-loop.md](docs/agent-loop.md).
