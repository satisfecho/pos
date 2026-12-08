# M7 Hardware and Network Requirements

**Status:** Discovery phase -- requirements documented, no purchases made
**Date:** 2026-12-09
**Branch:** `india-pos-development`

---

## 1. Deployment Model: Local LAN POS

```
                    RESTAURANT LAN
             (No Internet Required for Core Workflows)
                          |
              +-----------+-----------+
              |                       |
       Main POS Server          Wi-Fi / Ethernet
              |                       |
      +-------+-------+          +----+----+
      |       |       |          |         |
   Angular  FastAPI PostgreSQL  POS 2    POS 3
      |       |       |          |         |
      +-------+-------+          +---------+
              |
       Redis + WebSocket
              |
         Print Agent
              |
       Thermal Printers
       Kitchen / Receipt
```

**Core Principle:** The complete POS stack runs on a local server inside the restaurant. The backend, database, and print agent are on-premise. Internet is optional (for Razorpay, cloud backup, remote access).

---

## 2. Main POS Server (Local Server / Mini PC)

### 2.1 Minimum Specifications

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| **CPU** | 4 cores / 4 threads (Intel i3-12100 / AMD Ryzen 3 4100) | 6 cores / 12 threads (i5-12400 / Ryzen 5 5600) | PostgreSQL + Redis + FastAPI + ws-bridge all run here |
| **RAM** | 8 GB DDR4/DDR5 | 16 GB DDR4/DDR5 | PostgreSQL shared_buffers=2GB, Redis 512MB, app headroom |
| **Storage** | 256 GB NVMe SSD | 512 GB NVMe SSD | OS + Docker images + PostgreSQL data + backups + logs |
| **Network** | 1 GbE Ethernet | 1 GbE + Wi-Fi 6 (backup) | Wired to switch for stability |
| **USB Ports** | 2x USB 3.0 | 4x USB 3.0 | Printer connectivity, backup drive, UPS signaling |
| **OS** | Ubuntu 24.04 LTS / Debian 12 | Same | Docker + Docker Compose v2 |
| **Power** | 65W typical | 65-100W | Include in UPS sizing |

### 2.2 Candidate Hardware (India Market, Dec 2026)

| Form Factor | Models | Est. Price (INR) | Pros | Cons |
|-------------|--------|------------------|------|------|
| **Mini PC** | Beelink SER5/SEi12, Minisforum UM690/UM790, Intel NUC 12/13 | 35,000 - 55,000 | Compact, low power, quiet, VESA mount | Limited expandability |
| **SFF Desktop** | Dell OptiPlex 7010/7020 Micro, HP EliteDesk 800 G9 Mini, Lenovo ThinkCentre M70q | 45,000 - 70,000 | Enterprise support, 3yr warranty, managed | Larger, higher power |
| **Industrial PC** | OnLogic Karbon 700, Advantech UNO-137 | 80,000+ | Fanless, wide temp, DIN rail | Expensive, overkill |
| **Repurposed Laptop** | Any 8th gen+ Intel / Ryzen 3000+ | 0 (existing) | Zero cost | Battery as UPS, single Ethernet |

**Recommendation:** **Beelink SER5 Pro (Ryzen 7 7735HS) or Minisforum UM790 Pro** -- best price/performance, 32GB RAM configurable, dual 2.5GbE on some models, ~₹45,000.

### 2.3 Server Software Stack

```yaml
# docker-compose.local.yml (production overlay for local deployment)
services:
  db:
    image: postgres:18-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
    environment:
      - POSTGRES_DB=pos
      - POSTGRES_USER=pos
    healthcheck: pg_isready -U pos
    deploy:
      resources:
        limits:
          memory: 2G

  redis:
    image: redis:7-alpine
    volumes:
      - redisdata:/data
    command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
    healthcheck: redis-cli ping

  back:
    build: ./back
    environment:
      - PRODUCTION=true
      - PRODUCT_EDITION=india
    depends_on:
      db: {condition: service_healthy}
      redis: {condition: service_healthy}

  front:
    build: ./front
    depends_on: [back]

  haproxy:
    image: haproxy:2.8-alpine
    ports:
      - "80:80"      # HTTP (redirect to HTTPS if certs)
      - "443:443"    # HTTPS
    volumes:
      - ./haproxy/local.cfg:/usr/local/etc/haproxy/haproxy.cfg:ro
      - ./certs:/certs:ro
    depends_on: [front, back, ws-bridge]

  ws-bridge:
    build: ./ws-bridge
    environment:
      - PRODUCTION=true
    depends_on:
      db: {condition: service_healthy}

  print-agent:
    build: ./print-agent
    environment:
      - PRINT_AGENT_API_BASE=http://haproxy/api
      - KITCHEN_PRINTER_HOST=192.168.1.50
      - RECEIPT_PRINTER_HOST=192.168.1.51
    network_mode: host  # Direct LAN access to printers
    restart: unless-stopped
```

---

## 3. Billing Terminals (POS Clients)

### 3.1 Requirements

| Specification | Minimum | Recommended |
|---------------|---------|-------------|
| **Device** | Any modern browser device | Touchscreen all-in-one / tablet + stand |
| **Screen** | 1366x768 | 1920x1080 (15.6" - 21.5") |
| **Touch** | Single-touch | Multi-touch (capacitive) |
| **Network** | Wi-Fi 5 (802.11ac) | Wi-Fi 6 (802.11ax) + Ethernet dock |
| **Browser** | Chrome 110+ / Firefox 100+ / Edge 110+ | Chrome/Edge latest |
| **Peripherals** | USB barcode scanner (optional) | USB scanner + cash drawer trigger |

### 3.2 Candidate Devices (India)

| Type | Models | Est. Price | Notes |
|------|--------|------------|-------|
| **All-in-One Touch** | Posiflex KS-8317, Aures Yuno, HP Engage One | 45,000 - 75,000 | Integrated, reliable, VESA |
| **Tablet + Stand** | Samsung Galaxy Tab A9+ / S9 FE, iPad 10th gen + Heckler/StudioProper stand | 25,000 - 50,000 | Flexible, portable, cheaper |
| **Mini PC + Touch Monitor** | Beelink + Dell P2418HT / Elo 15" touch | 40,000 - 60,000 | Separate components, replaceable |

**Recommendation:** **Samsung Galaxy Tab A9+ (8GB/128GB) + Heckler WindFall stand** for counter; **Posiflex KS-8317** for main billing station. Total ~₹70,000 for 2 terminals.

---

## 4. Network Infrastructure

### 4.1 Topology

```
                    [ISP Modem/Router]
                          |
                    [Managed Switch] ---- [Main POS Server] (wired)
                          |      |      |
                    [AP 1] [AP 2]   [Printer 1] [Printer 2]
                          |      |
                    [POS Terminal 1] [POS Terminal 2]
                    [POS Terminal 3] ...
```

### 4.2 Network Requirements

| Component | Specification | Qty |
|-----------|---------------|-----|
| **Router** | Dual-WAN, VLAN support, VPN server (OpenVPN/WireGuard) | 1 |
| **Managed Switch** | 8-port Gigabit, VLAN, PoE+ (for APs) | 1 |
| **Access Points** | Wi-Fi 6, ceiling mount, PoE | 2 (min) |
| **Cabling** | Cat6 UTP, structured cabling | As needed |
| **UPS** | Online/Line-interactive, 1500VA+ | 1 |

### 4.3 IP Scheme (Example)

| Device | IP | VLAN |
|--------|-----|------|
| Main POS Server | 192.168.10.10 | 10 (Management) |
| Kitchen Printer | 192.168.10.50 | 10 |
| Receipt Printer | 192.168.10.51 | 10 |
| POS Terminals | DHCP (192.168.20.0/24) | 20 (Guest/Staff) |
| Access Points | 192.168.10.11-12 | 10 |
| Switch Mgmt | 192.168.10.1 | 10 |
| Router LAN | 192.168.10.254 | 10 |

**DHCP Reservations** for printers and server by MAC address.

### 4.4 Firewall Rules (Local)

| Source | Destination | Port | Protocol | Purpose |
|--------|-------------|------|----------|---------|
| POS Terminals (VLAN 20) | Main Server (192.168.10.10) | 443 | HTTPS | POS app, API |
| POS Terminals | Main Server | 443 | WSS | WebSocket (ws-bridge) |
| Print Agent (host network) | Printers | 9100 | TCP | ESC/POS raw |
| Main Server | Internet | 443 | HTTPS | Razorpay, backup, updates |
| Admin LAN | Main Server | 22 | SSH | Management |
| Admin LAN | Main Server | 80/443 | HTTPS | HAProxy stats, Grafana (if used) |

**No inbound from Internet to POS Server** -- all external connections initiated from LAN.

---

## 5. Thermal Printers

### 5.1 Requirements

| Role | Paper Width | Protocol | Interface | Qty |
|------|-------------|----------|-----------|-----|
| **Kitchen** | 80mm (or 58mm) | ESC/POS | Ethernet (JetDirect 9100) | 1-2 |
| **Receipt** | 58mm or 80mm | ESC/POS | Ethernet (JetDirect 9100) | 1-2 |
| **Bar** (optional) | 58mm | ESC/POS | Ethernet | 0-1 |

### 5.2 Compatible Models (India Market)

| Brand | Model | Paper | Interface | Est. Price | Devanagari Support |
|-------|-------|-------|-----------|------------|-------------------|
| **Epson** | TM-T88VII / TM-T20III | 80mm | Ethernet, USB, Serial | 22,000 - 30,000 | Code page via ESC/POS; raster mode for full Devanagari |
| **Epson** | TM-m30III | 58/80mm | Ethernet, USB, Bluetooth | 18,000 - 25,000 | Same |
| **Star Micronics** | TSP143IV / mC-Print3 | 58/80mm | Ethernet, USB, Bluetooth | 20,000 - 28,000 | StarPRNT SDK; good Unicode |
| **Bixolon** | SRP-350plusV / SRP-Q300 | 58/80mm | Ethernet, USB, Bluetooth | 15,000 - 22,000 | Basic; raster for Devanagari |
| **Citizen** | CT-S310II / CT-S851II | 58/80mm | Ethernet, USB | 14,000 - 20,000 | Limited; test required |

**Recommendation:** **Epson TM-T88VII (80mm kitchen) + TM-m30III (58mm receipt)** -- best ESC/POS compatibility, wide India support network, Devanagari via raster/bitmap mode.

### 5.3 Devanagari Printing

| Method | How It Works | Pros | Cons |
|--------|--------------|------|------|
| **ESC/POS Code Page** | Select code page (e.g., `ESC t n`), send bytes | Fast, native | Limited Devanagari support; conjuncts often broken |
| **Raster/Bitmap Mode** | `GS v 0` -- send 1-bit image of rendered text | Full Unicode, perfect rendering | Slower, larger payload, needs image generation |
| **Print Agent Raster** | Agent renders HTML→canvas→1-bit BMP → `GS v 0` | Best quality, any font | Requires Node/Python image lib; test on target printer |

**Decision:** Use **raster mode for receipts** (customer-facing, Devanagari critical), **code page for kitchen tickets** (speed, English/Hindi item names acceptable). Test `receiptline` or `receipt-printer-encoder` in print agent.

---

## 6. UPS Sizing

### 6.1 Load Calculation

| Device | Power (W) | Runtime Target |
|--------|-----------|----------------|
| Main POS Server (Mini PC) | 30-50W | 60 min |
| Managed Switch (8-port PoE) | 15-25W | 60 min |
| Access Points (2x PoE) | 10-15W each | 60 min |
| Router | 10-15W | 60 min |
| Thermal Printers (2x) | 20-30W each (peak) | 15 min (graceful shutdown) |
| **Total** | **~150-200W average** | |

### 6.2 UPS Selection

| Type | Model (India) | VA / W | Runtime @ 150W | Est. Price |
|------|---------------|--------|----------------|------------|
| **Line-Interactive** | APC BX1100C-IN / CX1100C-IN | 1100VA / 660W | ~30 min | ₹7,000 |
| **Line-Interactive** | APC BX1600C-IN | 1600VA / 960W | ~45 min | ₹10,000 |
| **Online (Double Conversion)** | APC SRT1000XLI / SRT1500XLI | 1000VA/900W / 1500VA/1350W | 60+ min | ₹25,000+ |
| **Mini UPS (for server only)** | Lapguard LG1200 / Zebronics ZEB-U725 | 1200VA / 720W | 20 min | ₹3,500 |

**Recommendation:** **APC BX1600C-IN (1600VA)** -- sufficient for full stack 45 min, USB signaling for graceful shutdown via `apcupsd` / `NUT`. Add **mini UPS** for server-only if budget constrained.

### 6.3 Graceful Shutdown (Consistent NUT Configuration)

```bash
# On main server: install nut (Network UPS Tools)
apt install nut

# /etc/nut/ups.conf
cat > /etc/nut/ups.conf <<'EOF'
[apc]
    driver = usbhid-ups
    port = auto
    desc = "APC BX1600C-IN"
EOF

# /etc/nut/upsd.users
cat > /etc/nut/upsd.users <<'EOF'
[upsmon]
    password = secretpassword
    upsmon master
    actions = SET
    instcmds = ALL
EOF

# /etc/nut/upsmon.conf
cat > /etc/nut/upsmon.conf <<'EOF'
MONITOR apc@localhost 1 upsmon secretpassword master
MINSUPPLIES 1
SHUTDOWNCMD "/usr/local/bin/pos-shutdown.sh"
NOTIFYCMD /usr/local/bin/ups-notify.sh
POLLFREQ 5
POLLFREQALERT 5
HOSTSYNC 15
DEADTIME 15
POWERDOWNFLAG /etc/killpower
RBWARNTIME 43200
NOCOMMWARNTIME 300
FINALDELAY 5
EOF
```

```bash
#!/bin/bash
# /usr/local/bin/pos-shutdown.sh
cd /opt/pos
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml down --timeout 60
systemctl poweroff
```

> **Note:** Username is `upsmon`, UPS name is `apc@localhost` -- consistent across all configs.

---

## 7. Local TLS & Certificate Management

### 7.1 Options

| Approach | How | Pros | Cons |
|----------|-----|------|------|
| **Self-signed + CA install** | Generate CA, sign server cert, install CA on all terminals | Free, works offline | Manual CA install on each device |
| **mkcert (local CA)** | `mkcert -install` on server, `mkcert pos.local` | Trusted by browsers, auto-installs | Requires `pos.local` DNS or `/etc/hosts` |
| **Let's Encrypt (DNS-01)** | Real cert via DNS challenge (e.g., Cloudflare) | Publicly trusted, auto-renew | Needs Internet + DNS API |
| **Step CA / Smallstep** | Local ACME server, issue short-lived certs | Automated, proper PKI | More complex setup |

### 7.2 Recommendation for Local LAN

**Use `mkcert` with a local DNS name (`pos.local` or `restaurant.local`):**

1. On server: `mkcert -install && mkcert pos.local "*.pos.local" 192.168.10.10`
2. Copy `pos.local+2.pem` and `pos.local+2-key.pem` to `./certs/`
3. Configure HAProxy:
   ```haproxy
   frontend https_in
       bind *:443 ssl crt /certs/pos.local.pem
       # ...
   ```
4. On each terminal: add `192.168.10.10 pos.local` to `/etc/hosts` (or use router DNS)
5. Browser trusts cert automatically (mkcert CA installed on server; export CA cert to terminals if needed)

**For terminals without mkcert CA:** Export `rootCA.pem` from `mkcert -CAROOT`, install as trusted root on Windows/macOS/Android/iOS.

---

## 8. Encrypted Backup Destination

### 8.1 Backup Strategy (Current Implementation)

| Tier | Frequency | Retention | Destination |
|------|-----------|-----------|-------------|
| **Full DB** | Daily 02:00 | 30 days | Local USB + Cloud (optional) |
| **Config/Secrets** | On change | 90 days | Local USB (encrypted) |
| **Uploads/Images** | Daily | 30 days | Local USB |

> **Note:** "Incremental WAL" tier with WAL-G/pgBackRest is **NOT YET IMPLEMENTED** (target: M10). Current backup is daily `pg_dump` only.

### 8.2 Encryption

```bash
# Using age (modern, simple) or gpg
# Generate key once:
age-keygen -o /root/backup-age-key.txt
# Public key for encryption: age1xxxx...
# Private key for decryption: AGE-SECRET-KEY-... (store OFFSITE)

# Backup script (daily cron):
#!/bin/bash
docker exec pos-db pg_dump -U pos pos | \
  age -r age1xxxx... -o /backup/pos_$(date +%F).sql.age
# Verify:
age -d -i /root/backup-age-key.txt -o /tmp/test.sql /backup/pos_latest.sql.age
```

**Decryption Key Storage (Corrected):**

| Key | Location | Access |
|-----|----------|--------|
| **Age public key** (`age1...`) | Server `config.env` / backup script | Encryption only |
| **Age private key** (`AGE-SECRET-KEY-...`) | **Offsite only** (printed QR, password manager, separate USB) | Decryption only |
| **Server backup script** | References public key only | Cannot decrypt |

**The private decryption key is NEVER stored on the server.** The backup script only encrypts. Decryption requires the offsite private key.

### 8.3 Cloud Backup (Optional, Customer-Owned)

| Provider | Method | Est. Cost (100GB/mo) |
|----------|--------|---------------------|
| **AWS S3** | `aws s3 cp` + lifecycle | ₹700 |
| **Backblaze B2** | `b2 sync` | ₹400 |
| **Wasabi** | `s3cmd` | ₹500 |
| **Google Drive** | `rclone` | Free (15GB) / ₹1,300 (100GB) |
| **Nextcloud (self-hosted)** | WebDAV | Customer server |

**Recommendation:** Local encrypted USB + optional Backblaze B2 (customer owns account). Test restore monthly.

> **PITR / WAL-G:** NOT YET IMPLEMENTED (target: M10). Current RPO = ≤24h (daily snapshot). Do not claim point-in-time recovery.

---

## 9. LAN Operation Without Internet

### 9.1 Features That Work Offline

| Feature | Works? | Notes |
|---------|--------|-------|
| Login (local users) | ✅ | JWT from local backend |
| Product management | ✅ | Local DB |
| Table management | ✅ | Local DB |
| New orders (dine-in/takeaway) | ✅ | Local DB |
| Billing calculations | ✅ | GST calculator local |
| Cash settlement | ✅ | Local ledger |
| Manual UPI recording | ✅ | Staff verifies in merchant app |
| Kitchen display | ✅ | WebSocket local |
| Inventory | ✅ | Local DB |
| Local reports | ✅ | Local DB |
| Thermal receipt printing | ✅ | Print agent local |
| Kitchen ticket printing | ✅ | Print agent local |
| Staff permissions | ✅ | Local RBAC |
| Local backup | ✅ | USB drive |

### 9.2 Features Requiring Internet

| Feature | Fallback When Offline |
|---------|----------------------|
| Razorpay live payments | Disabled; cash/manual UPI only |
| Cloud backup upload | Queued; uploads when online |
| Email (SMTP) | Queued in local outbox |
| WhatsApp notifications | Disabled |
| Remote access / monitoring | Unavailable |
| Software updates | Manual via USB |
| Time sync (NTP) | Use local RTC + periodic GPS/time source |

### 9.3 Offline Detection & UX

- Backend `/health` returns `{online: true, wan: false}` when LAN-only
- Frontend shows "LAN Mode" banner (non-blocking)
- Razorpay buttons hidden with tooltip "Internet required"
- Print agent continues polling local HAProxy

---

## 10. Installation, Updates, Monitoring, Recovery

### 10.1 First Installation (Runbook)

```bash
# 1. Prepare server (Ubuntu 24.04)
apt update && apt install -y docker.io docker-compose-plugin git curl
# 2. Clone repo
git clone https://github.com/yashmagar02/pos.git /opt/pos
cd /opt/pos
# 3. Configure
cp config.env.example config.env
# Edit config.env: PRODUCT_EDITION=india, secrets, CORS_ORIGINS=http://pos.local
# 4. Generate TLS
mkcert -install && mkcert pos.local "*.pos.local" 192.168.10.10
mkdir -p certs && cp pos.local+*.pem certs/
# 5. Start
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml up -d
# 6. Migrate
docker compose --env-file config.env exec back python -m app.migrate
# 7. Seed demo (optional)
docker compose --env-file config.env exec back python -m app.seeds.seed_demo_tables
# 8. Verify
curl -k https://pos.local/api/health
# 9. Register first owner at https://pos.local/register
```

### 10.2 Update Procedure

```bash
cd /opt/pos
git fetch origin
git checkout india-pos-development
git pull origin india-pos-development
# Rebuild images
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml build back front
# Migrate
docker compose --env-file config.env exec back python -m app.migrate
# Rolling restart
docker compose --env-file config.env -f docker-compose.yml -f docker-compose.local.yml up -d --no-deps back front
# Verify
curl -k https://pos.local/api/health
```

### 10.3 Monitoring (Minimal)

| Check | Method | Alert |
|-------|--------|-------|
| API health | `curl -k https://pos.local/api/health` every 60s | Telegram/email if down 3x |
| Print agent heartbeat | `/api/print-jobs/status` | Alert if >120s |
| Disk space | `df -h /` | Alert >80% |
| Backup success | Check `/backup/pos_$(date +%F).sql.age` exists | Alert if missing |
| UPS status | `upsc ups@localhost` | Alert on battery |

**Tooling:** Simple cron + `curl` + `ntfy.sh` / Telegram bot. No Prometheus/Grafana required for pilot.

### 10.4 Recovery Procedures

| Scenario | Recovery Steps | RTO | RPO |
|----------|----------------|-----|-----|
| **Container crash** | `docker compose up -d` | <2 min | 0 |
| **Server reboot** | Auto-start via Docker restart policy | <3 min | 0 |
| **Database corruption** | Restore from latest `.age` backup | 15-30 min | ≤24h |
| **Full server loss** | New server + restore backup + DNS update | 2-4 hours | ≤24h |
| **Accidental data delete** | Point-in-time recovery (WAL-G) or backup | 30 min | ≤1h |
| **Print agent down** | Restart agent service; browser fallback | <1 min | 0 |

---

## 11. Bill of Materials (Estimated, India Dec 2026)

| Item | Qty | Unit Est. (INR) | Total Est. (INR) |
|------|-----|-----------------|------------------|
| **Main Server** (Beelink SER5 Pro, 32GB/512GB) | 1 | 48,000 | 48,000 |
| **POS Terminal 1** (Samsung Tab A9+ 8/128 + stand) | 1 | 35,000 | 35,000 |
| **POS Terminal 2** (Posiflex KS-8317) | 1 | 55,000 | 55,000 |
| **Kitchen Printer** (Epson TM-T88VII) | 1 | 26,000 | 26,000 |
| **Receipt Printer** (Epson TM-m30III) | 1 | 22,000 | 22,000 |
| **Managed Switch** (8-port Gigabit PoE+) | 1 | 8,000 | 8,000 |
| **Access Points** (Ubiquiti U6 Lite / TP-Link EAP670) | 2 | 6,000 | 12,000 |
| **Router** (MikroTik hAP ax³ / GL.iNet Flint 2) | 1 | 12,000 | 12,000 |
| **UPS** (APC BX1600C-IN) | 1 | 10,000 | 10,000 |
| **Cat6 Cabling + Patch Panel** | Lot | 8,000 | 8,000 |
| **USB Backup Drive** (2TB SSD) | 2 | 12,000 | 24,000 |
| **Misc (mounts, cables, labels)** | Lot | 5,000 | 5,000 |
| **TOTAL** | | | **~265,000 INR** |

*Note: Prices indicative; actual varies by vendor, GST, location. Customer purchases directly.*

---

## 12. Open Questions / Assumptions

| ID | Question | Assumption | Validation Needed |
|----|----------|------------|-------------------|
| HW-01 | Restaurant has stable power for 150W load | Yes | Site survey |
| HW-02 | Restaurant LAN cabling exists or can be run | Yes | Site survey |
| HW-03 | Printers support ESC/POS over Ethernet 9100 | Yes | Model confirmation |
| HW-04 | Devanagari raster printing works on target printers | Yes | Test print in M7 |
| HW-05 | Customer accepts self-signed TLS with mkcert | Yes | Demo to owner |
| HW-06 | Internet available for initial setup/updates | Yes | Confirm ISP |
| HW-07 | Customer owns/controls backup destination | Yes | Contract clause |
| HW-08 | Staff comfortable with tablet + stand for billing | Yes | Training session |

---

## 13. Next Steps

1. **Site survey** at pilot restaurant -- validate HW-01 through HW-08
2. **Test print Devanagari** on candidate printers (Epson TM-T88VII, TM-m30III)
3. **Confirm hardware procurement** -- customer orders directly
4. **Prepare installation media** -- USB with Docker images + config template
5. **Schedule installation window** -- 2-3 hours on-site
6. **Document as-built** -- IPs, MACs, credentials, backup test results

---

**Prepared by:** Senior Software Engineer / Technical Lead  
**Status:** Discovery complete; ready for site survey and test prints