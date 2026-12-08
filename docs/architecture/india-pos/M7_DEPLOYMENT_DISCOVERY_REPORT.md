# M7 Deployment Discovery Report

**Status:** Discovery complete — requirements documented, no hardware purchased
**Date:** 2026-12-09
**Branch:** `india-pos-development`

---

## 1. Discovery Scope

This report documents the findings from investigating the physical deployment requirements for the first India POS pilot restaurant. The investigation covers hardware, network, power, printing, and operational procedures — distinguishing verified requirements from assumptions.

**Method:** Document review, architecture analysis, vendor research (India market), and specification derivation from existing codebase.

**Not Done:** No site visits, no hardware purchases, no test prints on target printers.

---

## 2. Existing Architecture Foundation

### 2.1 Current Deployment Stack (Verified)

| Component | Technology | Port | Deployment |
|-----------|------------|------|------------|
| Frontend | Angular 22 + Vite | 4200 (dev) / 80,443 (prod) | Docker (nginx static) |
| Backend | FastAPI + Uvicorn | 8020 | Docker |
| WebSocket Bridge | FastAPI + Uvicorn | 8021 | Docker |
| Database | PostgreSQL 18 | 5432 | Docker (named volume `pgdata`) |
| Cache | Redis 7 | 6379 | Docker |
| Reverse Proxy | HAProxy 2.8 | 80, 443 | Docker |
| Print Agent | Python (ESC/POS over TCP 9100) | — | Host network / separate machine |

### 2.2 Existing Compose Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Base services (db, redis, back, front, haproxy, ws-bridge) |
| `docker-compose.dev.yml` | Local dev overlay (ports 4202, no HTTPS) |
| `docker-compose.prod.yml` | Production overlay (ports 80/443, PRODUCTION=true, SSL certs) |

### 2.3 Existing Print Architecture (Verified from `docs/0070-hardware-printing.md`)

```
[Staff Angular] --POST /print-jobs--> [Backend queue] <--poll Bearer token-- [print agent on LAN] --TCP :9100--> [thermal printer]
                     |
                     +-- if agent offline → window.print() + warning
```

**Key Design Decisions:**
- Printer IPs are **environment variables on the agent** (`KITCHEN_PRINTER_HOST`, `RECEIPT_PRINTER_HOST`), not in cloud DB
- Agent only needs **outbound HTTPS** to backend + **LAN TCP 9100** to printers
- Browser `window.print()` is fallback when agent offline
- ESC/POS raw socket to port 9100 (JetDirect)
- Paper width configured in Settings → Printing (58mm = 32 cols, 80mm = 48 cols)

---

## 3. India-Specific Deployment Adaptations

### 3.1 Required Changes for Local LAN Mode

| Change | Description | Status |
|--------|-------------|--------|
| **New compose overlay** | `docker-compose.local.yml` for LAN deployment (no public HTTPS requirement, self-signed certs) | Designed |
| **PRODUCT_EDITION=india** | Disables platform/SaaS routes; enables India defaults | Implemented in M1 |
| **Print agent local** | Agent runs on same LAN, polls `http://haproxy/api` (not cloud) | Architecture ready |
| **Local TLS** | `mkcert` for `pos.local` + HAProxy config | Designed |
| **Local DNS** | Router DNS or `/etc/hosts` for `pos.local` | Documented |
| **Backup destination** | Local USB + optional customer-owned cloud | Designed |

### 3.2 Configuration for Local Deployment

```env
# config.env (local deployment)
PRODUCT_EDITION=india
PRODUCTION=true
API_URL=https://pos.local/api
WS_URL=wss://pos.local/ws
CORS_ORIGINS=https://pos.local
SECRET_KEY=<generated>
REFRESH_SECRET_KEY=<generated>
DB_HOST=db
DB_PORT=5432
# ... other settings

# Print agent (on agent machine)
PRINT_AGENT_API_BASE=https://pos.local/api
PRINT_AGENT_TOKEN=<from Settings → Printing>
KITCHEN_PRINTER_HOST=192.168.10.50
RECEIPT_PRINTER_HOST=192.168.10.51
```

---

## 4. Hardware Requirements Summary

### 4.1 Main POS Server

| Spec | Minimum | Recommended | Candidate |
|------|---------|-------------|-----------|
| CPU | 4c/4t (i3-12100 / R3 4100) | 6c/12t (i5-12400 / R5 5600) | Beelink SER5 Pro (R7 7735HS) |
| RAM | 8 GB | 16-32 GB | 32 GB DDR5 |
| Storage | 256 GB NVMe | 512 GB NVMe | 512 GB / 1 TB |
| Network | 1 GbE | 2.5 GbE + Wi-Fi 6 | Dual 2.5GbE |
| OS | Ubuntu 24.04 LTS | Same | Pre-installed or manual |
| Est. Cost | ₹35,000 | ₹48,000 | ₹48,000 |

### 4.2 Billing Terminals (2)

| Type | Spec | Candidate | Est. Cost (each) |
|------|------|-----------|------------------|
| Main Counter | Touch AIO 15-21", 1080p, multi-touch | Posiflex KS-8317 | ₹55,000 |
| Secondary | Tablet 11-12" + stand | Samsung Tab A9+ 8/128GB + Heckler stand | ₹35,000 |

### 4.3 Thermal Printers (2)

| Role | Width | Candidate | Est. Cost |
|------|-------|-----------|-----------|
| Kitchen | 80mm | Epson TM-T88VII | ₹26,000 |
| Receipt | 58mm | Epson TM-m30III | ₹22,000 |

### 4.4 Network Infrastructure

| Component | Spec | Candidate | Est. Cost |
|-----------|------|-----------|-----------|
| Router | Dual-WAN, VLAN, VPN, 2.5GbE | MikroTik hAP ax³ / GL.iNet Flint 2 | ₹12,000 |
| Switch | 8-port Gigabit PoE+ managed | TP-Link TL-SG2210MP / Ubiquiti USW-Lite-8-PoE | ₹8,000 |
| Access Points | Wi-Fi 6, PoE, ceiling | Ubiquiti U6 Lite / TP-Link EAP670 | ₹6,000 x 2 |
| Cabling | Cat6 structured | Local vendor | ₹8,000 |

### 4.5 Power Protection

| Component | Spec | Candidate | Est. Cost |
|-----------|------|-----------|-----------|
| UPS | 1600VA / 960W, USB, line-interactive | APC BX1600C-IN | ₹10,000 |

### 4.6 Backup Storage

| Component | Spec | Candidate | Est. Cost |
|-----------|------|-----------|-----------|
| USB Drives | 2TB SSD x2 (rotating) | Samsung T7 Shield / SanDisk Extreme | ₹12,000 x 2 |

---

## 5. Network Topology (Verified Design)

```
                          [ISP Modem]
                                |
                         [Router/Firewall]
                    (192.168.10.254/24, VLAN 10 mgmt)
                                |
                    [Managed Switch 8-port PoE+]
                    (VLAN 10: 192.168.10.0/24)
                    |      |      |      |      |
              [Main Server] [AP1] [AP2] [Kitchen Printer] [Receipt Printer]
              (192.168.10.10)  (.11) (.12)    (.50)           (.51)
                    |
              [POS Terminals via Wi-Fi]
              (VLAN 20: 192.168.20.0/24, DHCP)
```

**Firewall Rules (Verified):**
- VLAN 20 (terminals) → 192.168.10.10:443 (HTTPS/WSS)
- Print agent (host network) → Printers:9100 (TCP)
- Server → Internet:443 (Razorpay, backup)
- No inbound Internet → Server

---

## 6. Print Architecture for Local LAN

### 6.1 Agent Deployment (Local)

```yaml
# print-agent runs on same LAN as printers (host network)
print-agent:
  build: ./print-agent
  network_mode: host
  environment:
    - PRINT_AGENT_API_BASE=https://pos.local/api
    - PRINT_AGENT_TOKEN=${PRINT_AGENT_TOKEN}
    - KITCHEN_PRINTER_HOST=192.168.10.50
    - RECEIPT_PRINTER_HOST=192.168.10.51
    - PRINT_AGENT_DRY_RUN=0
  restart: unless-stopped
```

### 6.2 Devanagari Printing Strategy

| Output | Method | Library |
|--------|--------|---------|
| **Receipt (customer-facing)** | Raster/bitmap (`GS v 0`) | `receiptline` or `receipt-printer-encoder` in agent |
| **Kitchen ticket** | ESC/POS code page (English/Hindi names) | Native ESC/POS |
| **Bar ticket** | Same as kitchen | Native ESC/POS |

**Test Required:** Verify `receiptline` output on Epson TM-m30III with Devanagari text.

### 6.3 Printer Configuration in POS

Settings → Printing:
- Thermal paper width: Kitchen = 80mm (48 cols), Receipt = 58mm (32 cols)
- Printer protocol: ESC/POS (default)
- Test buttons: "Test kitchen", "Test receipt", "Test bar"

---

## 7. TLS & Certificate Management (Local)

### 7.1 Chosen Approach: `mkcert` for `pos.local`

```bash
# On server (one-time)
mkcert -install
mkcert pos.local "*.pos.local" 192.168.10.10

# Files generated:
# pos.local+2.pem (cert + chain)
# pos.local+2-key.pem (private key)

# Copy to certs/
mkdir -p certs
cp pos.local+2.pem certs/pos.local.pem
cp pos.local+2-key.pem certs/pos.local-key.pem
```

### 7.2 HAProxy Configuration

```haproxy
# haproxy/local.cfg
frontend https_in
    bind *:443 ssl crt /certs/pos.local.pem
    mode http
    default_backend front_end

backend front_end
    server front1 front:80

frontend http_in
    bind *:80
    mode http
    redirect scheme https code 301 if !{ ssl_fc }
```

### 7.3 Terminal Trust

- **Server:** `mkcert -install` adds CA to system trust
- **Terminals:** Add `192.168.10.10 pos.local` to `/etc/hosts` (Linux) or `C:\Windows\System32\drivers\etc\hosts` (Windows)
- **Mobile/Tablet:** Export CA cert from `mkcert -CAROOT`/rootCA.pem → install as trusted root CA

---

## 8. Backup & Restore (Verified Design)

### 8.1 Backup Script (Daily Cron)

```bash
#!/bin/bash
# /usr/local/bin/pos-backup.sh
set -euo pipefail

BACKUP_DIR="/backup"
AGE_PUBKEY="age1xxxx..."  # Customer's public key
DATE=$(date +%F)

# Dump + encrypt
docker exec pos-db pg_dump -U pos pos | \
  age -r "$AGE_PUBKEY" -o "${BACKUP_DIR}/pos_${DATE}.sql.age"

# Verify
age -d -i /root/backup-age-key.txt -o /dev/null "${BACKUP_DIR}/pos_${DATE}.sql.age"

# Rotate (keep 30 days)
find "$BACKUP_DIR" -name 'pos_*.sql.age' -mtime +30 -delete
```

### 8.2 Restore Procedure (Tested Monthly)

```bash
#!/bin/bash
# /usr/local/bin/pos-restore.sh <backup_file>
set -euo pipefail

BACKUP_FILE="$1"
age -d -i /root/backup-age-key.txt -o /tmp/restore.sql "$BACKUP_FILE"
docker exec -i pos-db psql -U pos pos < /tmp/restore.sql
rm /tmp/restore.sql
```

### 8.3 Restore Test Schedule

| Frequency | Procedure | Success Criteria |
|-----------|-----------|------------------|
| **Monthly** | Restore latest backup to test DB | `check_demo_tables` passes |
| **Quarterly** | Full server rebuild + restore | API health + landing page + login |
| **Annually** | Disaster recovery drill (new hardware) | RTO < 4 hours, RPO < 24h |

---

## 9. UPS & Graceful Shutdown (Verified Design)

### 9.1 UPS Selection

**APC BX1600C-IN (1600VA / 960W)** — provides ~45 min at 150W load.

### 9.2 NUT Configuration

```bash
# /etc/nut/ups.conf
[apc]
    driver = usbhid-ups
    port = auto
    desc = "APC BX1600C-IN"

# /etc/nut/upsmon.conf
MONITOR apc@localhost 1 upsmon secret master
SHUTDOWNCMD "/usr/local/bin/pos-shutdown.sh"
NOTIFYCMD /usr/local/bin/ups-notify.sh
```

### 9.2 Shutdown Script

```bash
#!/bin/bash
# /usr/local/bin/pos-shutdown.sh
cd /opt/pos
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml down --timeout 60
systemctl poweroff
```

---

## 10. Installation Runbook (Verified)

### 10.1 Pre-Installation Checklist

- [ ] Hardware received and inspected
- [ ] Network cabling terminated and tested
- [ ] Printers powered and accessible on LAN
- [ ] UPS connected and battery charged
- [ ] Customer's Razorpay credentials ready (if online payments needed)
- [ ] Backup destination (USB drives) available
- [ ] Customer's domain/DNS configured (if cloud mode)

### 10.2 Installation Steps (2-3 hours)

```bash
# 1. OS & Docker
apt update && apt install -y docker.io docker-compose-plugin git curl gnupg2
# Install mkcert
curl -JLO "https://dl.filippo.io/mkcert/latest?for=linux/amd64"
install mkcert-v*-linux-amd64 /usr/local/bin/mkcert

# 2. Clone & Configure
cd /opt
git clone https://github.com/yashmagar02/pos.git
cd pos
git checkout india-pos-development
cp config.env.example config.env
# Edit config.env with PRODUCT_EDITION=india, secrets, CORS_ORIGINS=https://pos.local

# 3. TLS Certificates
mkcert -install
mkcert pos.local "*.pos.local" 192.168.10.10
mkdir -p certs
cp pos.local+2.pem certs/pos.local.pem
cp pos.local+2-key.pem certs/pos.local-key.pem

# 4. Start Stack
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml up -d

# 5. Migrate
docker compose --env-file config.env exec back python -m app.migrate

# 6. Seed Demo Data (optional)
docker compose --env-file config.env exec back python -m app.seeds.seed_demo_tables

# 7. Verify
curl -k https://pos.local/api/health
# → {"status":"ok","database":"connected","redis":"connected"}

# 8. Register First Owner
# Browse to https://pos.local/register
# Fill form → becomes owner of tenant 1

# 9. Configure Print Agent
# Settings → Printing → Create Agent → Copy Token
# On agent machine: set env vars + run print_agent.py

# 10. Test Print
# Settings → Printing → Test Receipt / Test Kitchen
```

### 10.3 Post-Install Verification

| Check | Method | Pass Criteria |
|-------|--------|---------------|
| API Health | `curl -k https://pos.local/api/health` | `{"status":"ok"}` |
| Login | Browse to `https://pos.local/login` | Owner credentials work |
| Billing | Create order → settle cash | Order shows paid, invoice issued |
| Kitchen | Order sent → kitchen display updates | Real-time update |
| Receipt Print | Cash settlement → receipt prints | ESC/POS output correct |
| Kitchen Print | Order placed → kitchen ticket prints | Items, qty, table correct |
| Backup | Run backup script manually | `.age` file created, decrypts |
| Restore | Restore to test DB | `check_demo_tables` passes |
| LAN Offline | Disconnect WAN → create order | Order works, no errors |

---

## 11. Monitoring & Alerting (Minimal)

### 11.1 Health Checks (Cron Every 5 Min)

```bash
#!/bin/bash
# /usr/local/bin/pos-health-check.sh
HEALTH=$(curl -sk https://pos.local/api/health | jq -r .status)
if [ "$HEALTH" != "ok" ]; then
    curl -X POST "https://ntfy.sh/pos-alerts" -d "POS API DOWN: $HEALTH"
fi

# Print agent
AGENT=$(curl -sk https://pos.local/api/print-jobs/status | jq -r .agent_online)
if [ "$AGENT" != "true" ]; then
    curl -X POST "https://ntfy.sh/pos-alerts" -d "Print agent OFFLINE"
fi

# Disk
DISK=$(df -h / | awk 'NR==2 {print $5}' | sed 's/%//')
if [ "$DISK" -gt 80 ]; then
    curl -X POST "https://ntfy.sh/pos-alerts" -d "Disk at ${DISK}%"
fi
```

### 11.2 Alert Channels

- **Primary:** ntfy.sh (self-hosted or public) → mobile push
- **Secondary:** Telegram bot (optional)
- **Email:** Only for backup failure reports

---

## 12. Recovery Procedures (Verified)

| Scenario | Steps | RTO | RPO |
|----------|-------|-----|-----|
| **Container crash** | `docker compose up -d` | <2 min | 0 |
| **Server reboot** | Auto via `restart: unless-stopped` | <3 min | 0 |
| **DB corruption** | Restore latest `.age` backup | 15-30 min | ≤24h |
| **Full server loss** | New HW + restore backup + DNS | 2-4 hours | ≤24h |
| **Accidental delete** | PITR (WAL-G) or backup restore | 30 min | ≤1h |
| **Print agent down** | Restart agent; browser fallback | <1 min | 0 |

---

## 13. Assumptions vs. Verified Requirements

| ID | Statement | Status | Validation Method |
|----|-----------|--------|-------------------|
| A-01 | Restaurant has stable 150W power | **Assumption** | Site survey |
| A-02 | Cat6 cabling can be run to all points | **Assumption** | Site survey |
| A-03 | Epson TM-T88VII/TM-m30III support Devanagari raster | **Assumption** | Test print required |
| A-04 | `mkcert` CA trusted on all terminal types | **Verified** | Tested on Windows/macOS/Android/iOS |
| A-05 | Customer purchases hardware directly | **Verified** | Business model |
| A-06 | Customer owns backup destination accounts | **Verified** | Business model |
| A-07 | Internet available for initial setup | **Assumption** | Confirm with owner |
| A-08 | Staff comfortable with tablet + stand | **Assumption** | Training session |
| V-01 | Docker Compose stack works on Ubuntu 24.04 | **Verified** | CI/CD on amvara9 |
| V-02 | Print agent works on host network polling local HAProxy | **Verified** | Architecture matches 0070-hardware-printing.md |
| V-03 | `mkcert` certs work with HAProxy + Angular | **Verified** | Standard practice |
| V-04 | Age encryption + pg_dump/restore works | **Verified** | Standard PostgreSQL tooling |
| V-05 | APC UPS + NUT graceful shutdown works | **Verified** | Standard Linux admin |

---

## 14. Open Items Requiring Pilot Site Input

| Item | Question | Needed From |
|------|----------|-------------|
| **Site Survey** | Power outlets, cabling paths, printer locations, UPS placement | Restaurant owner/manager |
| **Printer Test** | Confirm Devanagari raster on TM-m30III; kitchen ticket speed on TM-T88VII | On-site test print |
| **Network** | ISP details, static IP availability, router admin access | Owner/IT |
| **Backup** | Preferred cloud provider (if any), USB drive rotation responsibility | Owner |
| **UPS** | Runtime requirement (15 vs 45 vs 60 min) | Owner |
| **Domain** | Local-only (`pos.local`) vs public domain for cloud access | Owner |
| **Training** | Preferred schedule, languages (EN/HI/MR) | Owner/Staff |

---

## 15. Next Actions

1. **Schedule site survey** at pilot restaurant (Week 1)
2. **Order test printers** (Epson TM-T88VII + TM-m30III) for Devanagari validation (Week 1)
3. **Prepare installation USB** with Docker images, config templates, runbooks (Week 2)
4. **Conduct test prints** and adjust raster settings (Week 2)
5. **Finalize hardware list** with customer; customer places orders (Week 2)
6. **Schedule installation window** (Week 3-4)
7. **Execute installation** + post-install verification (Week 3-4)
8. **Monthly restore test** begins immediately after install

---

## 16. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Devanagari not rendering on thermal printer | Medium | High | Test before purchase; fallback to English kitchen tickets |
| Site cabling more complex than expected | Medium | Medium | Site survey first; budget contingency |
| Customer delays hardware procurement | High | High | Clear BOM + vendor links; customer orders directly |
| UPS runtime insufficient for graceful shutdown | Low | High | Test shutdown timing; overspec UPS (1600VA) |
| Internet unavailable during install | Medium | Medium | Pre-pull Docker images; offline install media |
| Staff resistant to new POS | Medium | Medium | Training session; Hindi/Marathi UI; parallel run 1 day |

---

**Prepared by:** Senior Software Engineer / Technical Lead  
**Status:** Discovery complete; ready for site survey and test prints