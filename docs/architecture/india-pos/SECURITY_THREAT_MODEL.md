# India POS - Security Threat Model

**Status:** Phase 1 risk assessment. No dependency upgraded, no security control changed.
**Companion:** `PAYMENT_ARCHITECTURE.md`, `DEPLOYMENT_ARCHITECTURE.md`, `OFFLINE_ARCHITECTURE.md`, `adr/ADR-0007-licensing-and-distribution.md`

---

## 1. Method

This is a risk-based design review, not a penetration test. It combines:

1. Asset and trust-boundary modelling.
2. A threat register scored by impact and likelihood.
3. Evidence-based dependency review from the Phase 0 audit.
4. A test plan that can be executed before the pilot.

Risk score: `Low`, `Medium`, `High`, `Critical`. Scores are design judgements and are justified in each row. They are not CVSS scores.

---

## 2. Assets

| Asset | Why it matters | Where it lives |
|-------|----------------|----------------|
| Sales and payment records | Money, audit, GST filing | PostgreSQL |
| GST invoices and credit notes | Legal documents | PostgreSQL |
| Provider credentials | Direct financial loss if stolen | `tenant` columns today, proposed encrypted store |
| Staff credentials and sessions | Full operational control | JWT cookies, `user` table |
| Customer personal data | Privacy obligation | Orders, reservations, customers |
| Backups | Total data loss if leaked or lost | Local disk, NAS, object storage |
| Printer and device config | Operational disruption | Database and env vars |
| Source code and build artifacts | AGPL obligations and IP | Repository, images |

## 3. Actors

| Actor | Capability | Trust level |
|-------|------------|-------------|
| Owner | Full tenant control | High, but phishable |
| Manager | Operational control, refunds | Medium |
| Cashier and kitchen | Order and settlement actions | Medium |
| Guest | Token-scoped public actions | Low |
| Vendor support | Remote diagnostics | Low by default, elevated only with consent |
| Network attacker on LAN | Can reach exposed ports | Untrusted |
| Internet attacker | Can reach any public endpoint | Untrusted |
| Malicious insider | Valid credentials | Elevated but auditable |
| Supply chain attacker | Build or dependency compromise | Untrusted |

## 4. Trust boundaries

```mermaid
flowchart LR
  subgraph untrusted [Untrusted]
    Internet((Internet))
    Guest[Guest devices]
    LAN[Other LAN devices]
  end
  subgraph edge [Edge]
    TLS[TLS and reverse proxy]
  end
  subgraph app [Application]
    API[FastAPI]
    RBAC[Auth and RBAC]
    Tenant[Tenant scope]
  end
  subgraph data [Data]
    DB[(PostgreSQL)]
    Files[Uploads]
    Secrets[Secret store]
  end
  subgraph third [Third parties]
    RZP[Razorpay]
    SMTP[Mail]
  end
  Internet --> TLS
  Guest --> TLS
  LAN --> TLS
  TLS --> API
  API --> RBAC --> Tenant --> DB
  API --> Files
  API --> Secrets
  API --> RZP
  API --> SMTP
```

Boundary crossings that need validation: every HTTP request, every webhook, every file upload, every provider response, every restore from backup, every dependency install.

---

## 5. Threat register

### 5.1 Tenant isolation

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-TEN-01 | Cross-tenant read or write | Missing `tenant_id` filter in a new endpoint | High | Medium | High | 50 tenant-scoped tables, `TenantMixin`, manual filters | No database-level enforcement, no automated cross-tenant test per endpoint | Add contract tests that call every tenant-scoped endpoint with a second tenant's id and assert 403 or 404 |
| T-TEN-02 | IDOR on order, invoice, or payment ids | Sequential integer ids | High | Medium | High | Permission checks plus tenant checks in most handlers | Inconsistent patterns across the route surface | Central helper for tenant-scoped fetch; lint or test for direct `session.get` without tenant check |
| T-TEN-03 | Shared device leaks previous user data | Cached menu or queue data | Medium | Medium | Medium | Tenant id stored in cache record | No per-user separation on shared terminals | Clear user-specific state on logout; keep tenant cache |
| T-TEN-04 | Row-level security absent | Direct DB access | High | Low | Medium | DB not exposed publicly | App compromise gives all rows | Evaluate RLS for high-value tables in Phase 3 (ADR-0001) |

### 5.2 Authentication and permissions

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-AUTH-01 | Credential stuffing | Public login | High | High | High | Rate limiting exists | Per-IP limits can be bypassed by distributed sources | Add per-account lockout with backoff and alerting |
| T-AUTH-02 | Stolen session cookie | XSS or device access | High | Medium | High | `HttpOnly`, `Secure` in production, short access token, refresh rotation | Plain HTTP on LAN would drop `Secure` | Local TLS mandatory for LAN |
| T-AUTH-03 | Missing permission check | New endpoint | High | Medium | High | `require_permission` used widely | No automated coverage map | Test that every mutating route has a permission dependency |
| T-AUTH-04 | Owner account takeover | Phishing or weak password | Critical | Medium | High | Optional TOTP, passkeys | 2FA not mandatory | Recommend and prompt for owner 2FA at onboarding |
| T-AUTH-05 | Default secret in production | Misconfiguration | Critical | Medium | High | Production gate refuses default `SECRET_KEY` | Provider secrets and bootstrap state not covered | Extend gate to all secrets and installation readiness |
| T-AUTH-06 | Offline token reuse | Stolen device | High | Low | Medium | Token expiry | Long offline periods extend exposure | Bind refresh to device id; document revocation |
| T-AUTH-07 | Privilege escalation via role edit | Admin UI | High | Low | Medium | Role guard and owner-only paths | Verify owner-only invariants | Tests for each role transition |

### 5.3 Payment security

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-PAY-01 | Forged payment confirmation | Client claims success | Critical | Medium | Critical | Server-side retrieve for Stripe and Revolut | New Razorpay path must do the same | Never trust client; always fetch provider state |
| T-PAY-02 | Webhook forgery | Unsigned POST | Critical | High | Critical | No webhook endpoint yet | New surface | Signature over raw body with tenant secret, reject otherwise |
| T-PAY-03 | Webhook replay | Replayed valid event | High | Medium | High | None | New surface | Unique provider event id plus state guard |
| T-PAY-04 | Amount tampering | Client sends amount | Critical | Medium | High | Server computes due | Verify all new endpoints derive amount server-side | Reject client-supplied amount that differs from due |
| T-PAY-05 | Double charge on retry | Timeout then retry | High | Medium | High | None | New surface | Idempotency keys end to end |
| T-PAY-06 | Provider secret theft | DB dump or log | Critical | Medium | Critical | Plaintext tenant columns | No encryption at rest | Encrypt with key outside DB, redact logs |
| T-PAY-07 | Refund fraud | Staff abuse | High | Medium | High | No online refunds yet | New surface | Permission plus approval plus audit plus credit note |
| T-PAY-08 | Card data in logs | Debug logging | Critical | Low | High | No card handling | New integration could log payloads | Deny-list fields in logging; review |
| T-PAY-09 | Settlement manipulation | Edited import file | High | Low | Medium | None | New surface | Checksum, import audit, variance review |

### 5.4 LAN exposure

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-LAN-01 | Guest network reaches POS | Flat network | High | High | High | None | No network guidance enforced | VLAN guidance, firewall rules, installer check |
| T-LAN-02 | Cleartext credentials on LAN | HTTP | High | High | High | TLS only in prod profile | Dev profile has no TLS | Local TLS by default |
| T-LAN-03 | Rogue device on LAN | Unmanaged switch port | High | Medium | High | Auth required | No device inventory | `device_registration` and optional certificate |
| T-LAN-04 | Exposed database or Redis | Port published on a wider interface | Critical | Low | High | Base compose binds DB and Redis to `127.0.0.1` | A copied or edited compose file could publish on all interfaces | Document, lint compose overrides, firewall default deny |
| T-LAN-05 | Printer as attack surface | Open TCP 9100 | Medium | Low | Medium | LAN only | Printer firmware unknown | Isolate printer VLAN, no Internet |
| T-LAN-06 | Remote support backdoor | Vendor tunnel | High | Low | Medium | None | New process | Time-boxed consent, audit, no standing access |

### 5.5 Secrets and configuration

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-SEC-01 | Secret committed to repo | Developer error | Critical | Medium | High | Pre-commit secret scan, `.gitignore` | Not all paths covered | Keep scan, extend patterns, rotate on incident |
| T-SEC-02 | Secret in image layer | Dockerfile copy | High | Low | Medium | Build context review | No automated scan | Image scan in CI |
| T-SEC-03 | Secret in support bundle | Diagnostics export | High | Medium | Medium | None | New surface | Redact on export |
| T-SEC-04 | Weak bootstrap token | Predictable first-run token | High | Low | Medium | No bootstrap yet | New surface | Random, single use, printed to console only |

### 5.6 Backup and recovery

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-BKP-01 | Backup theft | Unencrypted dump on NAS | Critical | Medium | Critical | None | No encryption | Encrypt with owner key |
| T-BKP-02 | Backup loss | Single disk | Critical | Medium | High | None | No offsite | Optional object storage plus verification |
| T-BKP-03 | Unverified restore | Silent corruption | High | High | High | None | No drill | Weekly automated restore check |
| T-BKP-04 | Key loss | Owner loses key | High | Medium | Medium | None | No escrow | Printed recovery key guidance |

### 5.7 Webhooks and integrations

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-INT-01 | Malicious webhook payload | Crafted JSON | High | High | High | None | New surface | Schema validation plus signature plus size limit |
| T-INT-02 | SSRF via provider callback URL | Configurable URL | High | Low | Medium | No such feature | Future risk | Allow-list provider hosts |
| T-INT-03 | Third-party outage causes data loss | No queue | High | Medium | Medium | Some retries | No outbox | Outbox pattern for provider and mail calls |
| T-INT-04 | Mail relay abuse | SMTP credentials | Medium | Low | Medium | Tenant SMTP | Plaintext secret | Encrypt, rate limit, monitor |

### 5.8 Offline synchronization

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-OFF-01 | Duplicate sale on sync | Retry | High | Medium | Medium | Unique idempotency key | Keys can collide across devices | Include device id |
| T-OFF-02 | Tampered queued price | Client edit | High | Low | Medium | Server re-resolves price | None for quantities or product ids | Validate against catalog, reject unknown |
| T-OFF-03 | Queue data theft | Device loss | Medium | Medium | Medium | Browser storage | No encryption | Clear on logout, document risk |
| T-OFF-04 | Forged offline order | Stolen token | High | Low | Medium | Auth required | Token lifetime | Device binding |

### 5.9 Licensing

| ID | Threat | Vector | Impact | Likelihood | Risk | Current control | Gap | Target |
|----|--------|--------|--------|------------|------|-----------------|-----|--------|
| T-LIC-01 | AGPL violation by distributor | No source offer | High | Medium | High | `LICENSE` present | No release process | Source offer in product and distribution |
| T-LIC-02 | Modified source not published | Network use without offer | High | Medium | High | None | No process | Publish fork source, document modifications |
| T-LIC-03 | Incompatible dependency license | New library | Medium | Low | Medium | Not audited | No license scan | License scan in CI |
| T-LIC-04 | Trademark conflict | Rebrand | Medium | Medium | Medium | Name not cleared | Not a legal review | Trademark search before launch |

---

## 6. Dependency vulnerability assessment

### 6.1 Method and evidence

- Frontend audit command: `npm audit --json` in `front/`.
- Production-only audit: `npm audit --omit=dev --json`.
- Backend audit: `pip-audit` is **not installed** in the container and could not be run. No backend dependency claim is made in this document. Installing it requires approval and is a Phase 2 task.
- No dependency was upgraded during Phase 1.

### 6.2 Frontend totals (measured)

| Scope | Critical | High | Moderate | Low | Total |
|-------|----------|------|----------|-----|-------|
| All dependencies | 0 | 21 | 10 | 1 | 32 |
| Production-only (`--omit=dev`) | 0 | 2 | 1 | 0 | 3 |

### 6.3 Classification

**Shipped runtime risk: low.** The production frontend image builds static assets and serves them with nginx (`front/Dockerfile.prod`, `front/nginx.conf`). No Node server runs in production. The `express` dependency tree is used by the optional SSR server (`front/src/server.ts`), which is not deployed. Therefore the three production-scope advisories are **build-path and optional-SSR** exposures, not live internet-facing services.

| Advisory group | Severity | Direct | Dependency path | Exploitability in this product | Resolution |
|----------------|----------|--------|-----------------|-------------------------------|------------|
| `body-parser` (multiple DoS) | High | No | `front` dependencies to `express@5.2.1` to `body-parser@2.2.2` | Only if SSR server is deployed and reachable; default production is static | Upgrade `express` when a compatible patched release is available; otherwise do not deploy SSR. Track. |
| `path-to-regexp` (ReDoS) | High | No | `express@5.2.1` to `router@2.2.0` to `path-to-regexp@8.3.0` | Same as above | Same as above |
| `qs` (DoS variants) | Moderate | No | `express` and `body-parser` | Same as above | Same as above |
| `@angular/build` | Moderate | Yes (dev) | Build tool | Build-time only | Upgrade in a planned Angular patch; not urgent |
| `karma`, `karma-jasmine`, `karma-jasmine-html-reporter` | Moderate | Yes (dev) | Test runner and `socket.io` tree | Test-time only, local | Replace or upgrade when test tooling is next touched |
| `puppeteer-core` | High | Yes (dev) | Test automation | Test-time only; downloads browsers | Upgrade in a planned tooling update |
| `ws`, `engine.io`, `socket.io-parser`, `socket.io-adapter` | High | No | `karma` to `socket.io` | Test-time only | Resolved by test tooling update |
| `brace-expansion`, `minimatch`, `picomatch`, `glob`, `rimraf` | High and Moderate | No | Build, test, and file globbing | Build-time; no untrusted input in normal build | Update with tooling |
| `lodash` | High | No | Transitive | Depends on call sites; not confirmed reachable | Audit usage before upgrade |
| `basic-ftp`, `get-uri`, `pac-proxy-agent`, `proxy-agent`, `follow-redirects` | High and Moderate | No | `puppeteer` and proxy stack | Test-time only | Tooling update |
| `extract-zip`, `@puppeteer/browsers`, `chromium-bidi`, `zod` | High | No | Puppeteer stack | Test-time only | Tooling update |
| `tmp` | High | No | Transitive | Build or test | Tooling update |
| `browserslist`, `baseline-browser-mapping` | High and Moderate | No | Build tooling | Build-time; malformed local config could crash build | Tooling update |
| `flatted` | High | No | Test tooling | Test-time | Tooling update |
| `@babel/core` | Low | No | Build | Build-time file read with crafted source map | Tooling update |

### 6.4 Decisions

1. **Do not run a bulk `npm audit fix`.** Several suggested fixes are semver-major downgrades (for example `@angular/build` to `19.1.9`), which would break the Angular 22 build.
2. **Do not deploy the SSR server** in the India product unless it is patched. The static nginx path is the supported production mode.
3. **Patch in three batches:** Angular build toolchain, test tooling (including Puppeteer and Karma), and the Express/SSR path if SSR is ever enabled.
4. **Backend audit is a release gate**, not optional. It must run before the pilot.

### 6.5 Backend dependency gap

| Item | Status |
|------|--------|
| `pip-audit` available | No |
| Alternative scanner configured | No |
| Claim of backend cleanliness | Not made |
| Required action | Install a scanner in a container with approval, or run an offline advisory database check, then record results |
| Gate | No pilot release without a backend advisory report |

---

## 7. Security test plan

### 7.1 Automated

| ID | Test | Frequency |
|----|------|-----------|
| ST-01 | Cross-tenant access on every tenant-scoped endpoint | CI |
| ST-02 | Permission matrix for every mutating endpoint | CI |
| ST-03 | Webhook signature rejection | CI |
| ST-04 | Webhook duplicate delivery | CI |
| ST-05 | Payment amount derived server-side | CI |
| ST-06 | Idempotency for create, confirm, refund | CI |
| ST-07 | Secret scan on staged files | Pre-commit and CI |
| ST-08 | Dependency audit for frontend and backend | CI, advisory until gate |
| ST-09 | Container image scan | CI |
| ST-10 | License scan | CI |
| ST-11 | Backup encrypt and restore verification | Weekly in pilot |
| ST-12 | Invoice immutability | CI |

### 7.2 Manual before pilot

| ID | Test | Pass condition |
|----|------|----------------|
| ST-M01 | LAN exposure scan | Only intended ports reachable from guest VLAN |
| ST-M02 | TLS configuration review | No weak protocol or cipher, valid certificate on terminals |
| ST-M03 | Login brute force | Lockout or backoff observed |
| ST-M04 | Session fixation and logout | New session on login, old session invalid |
| ST-M05 | 2FA enrollment and bypass attempt | Enforced when required |
| ST-M06 | Refund authorization | Non-manager cannot refund |
| ST-M07 | Backup theft simulation | Dump unreadable without key |
| ST-M08 | Restore drill | Data and numbering intact |
| ST-M09 | Offline tamper test | Edited queued price ignored |
| ST-M10 | Printer isolation | Printer cannot reach Internet |
| ST-M11 | Support access review | No standing access, consent recorded |
| ST-M12 | AGPL notice review | Source offer present in product and distribution |

### 7.3 Findings handling

| Severity | Action |
|----------|--------|
| Critical | Block release, fix, retest |
| High | Block pilot unless a written, owner-accepted residual risk exists |
| Medium | Fix before general availability, document workaround |
| Low | Track in backlog |

---

## 8. AGPL and distribution obligations

| Obligation | Implementation |
|------------|----------------|
| Provide complete corresponding source | Publish the fork repository and the exact build inputs for each release |
| Include license and notices | Ship `LICENSE` and third-party notices in the product and installer |
| Offer source to network users | A visible "Source code" link in the product footer and in the owner settings |
| Document modifications | Maintain a changes file per release |
| No additional restrictions | Do not add terms that contradict AGPL |
| Trademark separation | Product name and logo cleared separately from code license |

Commercial distribution is compatible with AGPL provided the source offer is honored. Legal counsel must confirm the exact offer wording.

---

## 9. Residual risks accepted for the pilot

| Risk | Reason accepted | Owner decision needed |
|------|-----------------|-----------------------|
| No Postgres RLS | Application scoping plus tests | Yes |
| Browser queue data loss on device wipe | Documented, fallback only | Yes |
| No warm standby server | Cost | Yes |
| Backend dependency audit pending | Must close before pilot | No, blocking |
| Plain HTTP possible in a trusted LAN mode | Compatibility for low-cost sites | Yes, with written acceptance |
| Single owner account | Operational simplicity | Recommend second manager |

---

## 10. Open security questions

| ID | Question | Blocks |
|----|----------|--------|
| SQ-01 | Is a third-party penetration test required before commercial launch? | Launch |
| SQ-02 | Which entity holds the backup encryption key? | Backup design |
| SQ-03 | Is remote support allowed, and what consent record is required? | Support tooling |
| SQ-04 | What is the incident response contact and timeline? | Operations |
| SQ-05 | Is cyber insurance required by the restaurant? | Commercial |
| SQ-06 | Which scanner will be approved for backend dependencies? | Release gate |
