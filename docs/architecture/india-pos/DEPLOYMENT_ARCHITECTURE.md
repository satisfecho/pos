# India POS - Deployment Architecture

**Status:** Phase 1 design baseline. No compose file, HAProxy config, or production setting changed.
**Companion:** `SYSTEM_ARCHITECTURE.md`, `OFFLINE_ARCHITECTURE.md`, `SECURITY_THREAT_MODEL.md`, `adr/ADR-0006-local-lan-topology.md`

---

## 1. Deployment models

| Model | Where it runs | Primary use | WAN dependency |
|-------|---------------|-------------|----------------|
| A. Local LAN | One server inside the restaurant | Default commercial offering | Optional |
| B. Customer-owned cloud | Restaurant's own VPS or cloud account | Multi-device access, no on-site server | Required |
| C. Hybrid | Local server plus object storage in customer cloud | Backup and remote reporting | Periodic |

Model A is the reference. A feature that only works in Model B is a defect for this product.

---

## 2. Current stack (verified)

| Service | Image or build | Role | Ports |
|---------|----------------|------|-------|
| `db` | PostgreSQL 18 Alpine | System of record | 5432 internal, 5433 host in dev |
| `redis` | Redis | Rate limiting, cache, pub/sub | 6379 |
| `back` | `pos-back:latest` | FastAPI application | 8020 internal |
| `front` | Angular build | Static assets plus dev server in dev | 4200 internal |
| `ws-bridge` | Built from `back` | WebSocket fan-out | 8021 |
| `haproxy` | HAProxy | Edge routing and TLS | 4202 dev, 80 and 443 prod |

Routing in `haproxy/haproxy.cfg`:

- `/ws` to `pos-ws-bridge:8021`
- `/api` to `pos-back:8020` with the `/api` prefix stripped
- everything else to the frontend

Production overlay adds `PRODUCTION=true` for secure cookies and secret validation, and uses `haproxy.prod.cfg` with certificates.

### 2.1 Gaps for Model A

| Gap | Impact | Required change |
|-----|--------|-----------------|
| HAProxy dev config has no TLS | Credentials and session cookies in clear on LAN | Local TLS profile with a generated CA |
| Print agent assumes outbound HTTPS to a cloud backend | Printing depends on WAN in the current design | Server-side direct LAN delivery plus agent local mode |
| No local first-run wizard | Owner cannot install without vendor | Bootstrap service and wizard |
| No offline update path | Cannot patch without Internet | Signed offline update bundle |
| No scheduled encrypted backup | Data loss risk | Backup service and restore drill |
| No LAN device inventory | Cannot tell which terminals are authorized | `device_registration` and optional certificate pinning |
| Health check does not cover DB, Redis, disk, clock | Silent degradation | Extended local diagnostics |

---

## 3. Model A topology

```mermaid
flowchart TB
  subgraph isp [WAN]
    Internet((Internet))
    RZP[Razorpay]
  end

  subgraph premises [Restaurant premises]
    ONT[ONT or router]
    FW[Firewall]
    SW[Managed switch]
    AP[Wi-Fi access point]
    UPS[UPS]

    subgraph server [POS server - one host]
      HAP[HAProxy with local TLS]
      WEB[Angular static]
      API[FastAPI]
      WSB[WebSocket bridge]
      PG[(PostgreSQL)]
      RD[(Redis)]
      PRD[Print dispatcher]
      BKP[Backup agent]
    end

    T1[Billing terminal 1 - wired]
    T2[Billing terminal 2 - wired]
    KDS[Kitchen display - wired]
    CDS[Customer display]
    RP[Receipt printer 80 mm]
    KP1[Kitchen printer 1]
    KP2[Kitchen printer 2]
    NAS[Local backup disk]
  end

  Internet --> ONT --> FW --> SW
  FW --> HAP
  SW --> T1
  SW --> T2
  SW --> KDS
  SW --> CDS
  SW --> RP
  SW --> KP1
  SW --> KP2
  HAP --> WEB
  HAP --> API
  HAP --> WSB
  API --> PG
  API --> RD
  API --> PRD
  PRD --> RP
  PRD --> KP1
  PRD --> KP2
  BKP --> PG
  BKP --> NAS
  API -. when WAN up .-> RZP
  UPS --> server
  UPS --> SW
  UPS --> ONT
```

### 3.1 Hardware baseline

| Item | Minimum | Recommended | Notes |
|------|---------|-------------|-------|
| Server | 4 core x86, 8 GB RAM, 128 GB SSD | 6 core, 16 GB RAM, 512 GB SSD | Mini-PC is sufficient; avoid ARM for printer tooling uncertainty |
| UPS | 600 VA | 1 kVA with USB monitoring | Must cover server, switch, ONT |
| Network | Gigabit switch, wired billing terminals | Managed switch with VLAN support | Wi-Fi only for guest devices |
| Receipt printer | 80 mm ESC/POS with Ethernet | Same plus auto-cutter and cash drawer port | 58 mm supported but cramped for GST fields |
| Kitchen printer | 80 mm ESC/POS with Ethernet | One per station | Thermal paper and spare rolls stocked |
| Terminal | Any modern Chromium browser | Dedicated tablet or mini-PC in kiosk mode | No app install required |
| Backup target | USB SSD | NAS plus optional object storage | Encrypted |

### 3.2 Network plan

| VLAN | Devices | Access |
|------|---------|--------|
| POS | Server, billing terminals, KDS, printers | Server reachable on 443 only |
| Guest | Customer Wi-Fi | No route to POS VLAN |
| Management | Switch, UPS, router | Vendor support only with consent |

- Server has a static LAN address reserved by DHCP or configured statically.
- Local DNS name, for example `pos.restaurant.local`, resolves to the server.
- mDNS fallback for small sites without a DNS server.
- Internet egress allowed only for Razorpay, backup target, and update source.
- No inbound port forwarding by default. Remote support is opt-in and time-boxed.

---

## 4. Local authentication and sessions

| Concern | Design |
|---------|--------|
| Login | Existing JWT access and refresh cookies, `PRODUCTION=true` for secure cookies |
| TLS | Locally generated CA installed on managed terminals; certificate for the server hostname |
| Plain HTTP | Allowed only in a documented "trusted LAN" mode with a visible warning and no guest VLAN route |
| Session lifetime | Short access token, refresh rotation as today |
| Staff 2FA | TOTP and passkeys already supported; recommended for owner and manager |
| Device trust | Optional client certificate per registered terminal; required for kiosk deployments |
| Break-glass | Local owner recovery procedure using server console, documented in the runbook |
| Password policy | Existing policy; no change |

Local TLS matters because cookies marked `Secure` do not travel over plain HTTP, and the product must not be shipped with a weakened cookie policy.

---

## 5. Service startup and migrations

```mermaid
flowchart LR
  Start[Compose up] --> DB[(db healthy)]
  DB --> RD[(redis healthy)]
  RD --> Mig[Migrations]
  Mig --> API[back healthy]
  API --> WS[ws-bridge healthy]
  API --> FE[front healthy]
  FE --> HA[haproxy healthy]
  HA --> Ready[Installation ready]
```

Rules:

1. The application never serves traffic before migrations complete. Current deploy script already enforces this ordering; the LAN profile must too.
2. Migrations are forward-only and idempotent where the repository already expects it (`app.migrate --sync-idempotent`).
3. Startup fails closed if the schema version is newer than the application, to prevent data corruption after a rollback.
4. Health endpoints are checked by Compose and by the installer.

---

## 6. Printing without Internet

The current print agent polls the backend over HTTPS and writes ESC/POS to a printer on TCP 9100. That works in Model B. In Model A it must not require WAN.

### 6.1 Target printing paths

| Path | Description | When used |
|------|-------------|-----------|
| Server direct | Backend dispatcher opens TCP to printer LAN address and writes bytes | Default in Model A |
| Local agent | Agent runs on the server or a terminal, polls `127.0.0.1` or LAN backend | When the backend cannot reach the printer directly |
| Browser print | Staff prints from the browser print dialog | Fallback and for non-thermal documents |

### 6.2 Printer addressing

- Printer IP addresses and ports are stored as tenant settings, not only as agent environment variables. This is a change from today, where `PRINT_AGENT_*` env vars hold them.
- Each printer has a role: `receipt`, `kitchen`, `bar`, `label`.
- A test print is part of onboarding.
- Failed jobs retry with backoff and are visible in a queue screen.

### 6.3 Capability checks

| Check | Purpose |
|-------|---------|
| TCP reachability | Printer is on and reachable |
| Paper width | 58 or 80 mm layout |
| Code page | Devanagari support for Hindi and Marathi |
| Cash drawer | Kick command supported |

A printer that cannot render Devanagari must still print a readable transliterated or English receipt; the UI warns at setup. Silent mojibake is unacceptable.

---

## 7. Backup and recovery

### 7.1 Backup design

```mermaid
flowchart LR
  PG[(PostgreSQL)] --> Dump[Encrypted pg_dump]
  Files[uploads] --> Tar[Encrypted archive]
  Dump --> Local[Local disk or NAS]
  Tar --> Local
  Local --> Offsite[Customer object storage - optional]
  Local --> Verify[Restore verification]
```

| Aspect | Design |
|--------|--------|
| Frequency | Daily full dump, optional WAL archiving for 15 minute RPO |
| Scope | Database plus `back/uploads/` plus configuration export without secrets |
| Encryption | Age or GPG with owner-held key; key escrow guidance provided |
| Retention | 30 daily, 12 monthly, configurable |
| Verification | Weekly automated restore into a scratch database and row-count comparison |
| Offsite | Customer-owned object storage, optional |
| Restore | Documented runbook with a timed drill before go-live |

### 7.2 Recovery procedure outline

1. Provision replacement host with the same installer version.
2. Install the stack without starting the application.
3. Restore the latest verified dump.
4. Restore uploads.
5. Apply configuration export.
6. Start services and run integrity checks, including GST numbering continuity.
7. Print a test receipt and run a test settlement.
8. Record the drill outcome.

RPO and RTO targets: 15 minutes and 60 minutes respectively when WAL is enabled; 24 hours and 60 minutes with dump-only.

---

## 8. Updates without Internet

### 8.1 Offline update bundle

A signed bundle contains:

- Container images or image tarballs for every service.
- The compose files and HAProxy config for the target version.
- Migration set and a checksum manifest.
- Release notes and rollback instructions.

### 8.2 Procedure

1. Download the bundle on a connected machine.
2. Verify signature and checksums.
3. Copy to the server over the LAN.
4. Take a backup and record the current version.
5. Load images, run migrations, restart services in order.
6. Run post-update smoke tests: health, login, test order, test print, test settlement in a sandbox tenant or with a voided order.
7. If any check fails, restore the previous images and database backup.

### 8.3 Rollback limits

Database migrations are forward-only. Rollback of the application without restoring the database is only safe when the release notes mark the migration as backward compatible. Every release must state this explicitly.

---

## 9. Customer-owned cloud deployment

| Concern | Design |
|---------|--------|
| Provider | Any VPS or cloud with Docker and a public IP |
| TLS | ACME certificate through the edge |
| DNS | Restaurant-owned domain or provider subdomain |
| Database | Managed Postgres allowed; keep the same schema |
| Object storage | Provider bucket for backups and uploads |
| Webhooks | Public endpoint for Razorpay |
| Scaling | Single instance; vertical scaling is enough for one restaurant |
| Patching | Automated image pull plus maintenance window |
| Data residency | Restaurant chooses region; document it |

Consistency rule: the same migrations, the same feature flags, and the same tests run in both models. No cloud-only code path for core billing.

---

## 10. Observability and support

| Signal | Local availability |
|--------|--------------------|
| Health endpoint | `/health` plus extended `/health/detail` proposed |
| Logs | Docker logs with rotation |
| Disk and database size | Local diagnostics page |
| Backup status | Last success, size, verification result |
| Print queue depth | Local screen |
| Clock and timezone | Displayed with warning if drift exceeds threshold |
| Version | Commit hash already exposed in the footer |
| Remote support | Opt-in tunnel or screen share, never a standing backdoor |

---

## 11. Installation checklist

| Step | Verification |
|------|--------------|
| Hardware and UPS installed | Power loss test on a non-trading day |
| Server static IP and local DNS | `ping pos.restaurant.local` from a terminal |
| TLS certificate installed and trusted | Browser shows valid certificate, no warning |
| Secrets generated, no defaults | Startup log shows no default secret warning |
| Owner account and second manager created | Both can log in |
| GST identity and rates configured | Test invoice shows correct split |
| Printers added and test printed | Receipt and kitchen ticket readable |
| Razorpay connected or cash-only acknowledged | Test payment in test mode |
| Backup configured and first backup verified | Restore into scratch succeeds |
| Offline drill | WAN disconnected, full sale and print completed |
| Staff trained | Checklist signed |

---

## 12. Single points of failure and recovery

See `SYSTEM_ARCHITECTURE.md` section 11 for the full table. Deployment-specific mitigations:

| SPOF | Mitigation |
|------|------------|
| Server host | UPS, spare disk image, documented restore, optional warm standby |
| Switch | Spare switch on site, wired terminals on separate ports |
| Printer | Two receipt printers where volume justifies, browser print fallback |
| Power | UPS sized for server plus network, generator where available |
| WAN | LAN-authoritative design, offline payment methods |
| Owner key loss | Printed recovery key in a safe, escrow guidance |

---

## 13. Open deployment questions

| ID | Question | Blocks |
|----|----------|--------|
| DQ-01 | Is plain HTTP on a trusted LAN acceptable for any pilot site? | TLS policy |
| DQ-02 | Which printer models will be certified, and do they render Devanagari? | Hardware list |
| DQ-03 | Is a warm standby server justified? | Cost and support model |
| DQ-04 | Who holds the backup encryption key: owner, vendor, or both? | Backup design |
| DQ-05 | Is remote support allowed, and under what consent and audit? | Support tooling |
| DQ-06 | Which Linux distribution and Docker version are supported? | Installer matrix |
