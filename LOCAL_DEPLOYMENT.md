# India POS — Local LAN Deployment Runbook

**Version:** M7a implementation  
**Branch:** `india-pos-development` (pinned commit `912b3df39`)  
**Target:** Single-restaurant LAN deployment on Ubuntu 24.04 LTS

---

## Overview

This runbook covers the complete lifecycle of a local LAN deployment of India POS:

1. **Fresh installation** — `./install-local.sh`
2. **Daily operations** — `./start-local.sh`, `./stop-local.sh`
3. **Updates** — `./update-local.sh`
4. **Health checks** — `./health-check-local.sh`

All scripts must be run from the project root (`/opt/pos`).

---

## Prerequisites

### Hardware
- **Server:** Ubuntu 24.04 LTS, 4+ cores, 8+ GB RAM, 256+ GB NVMe SSD
- **Network:** Managed switch, Wi-Fi AP, Cat6 cabling
- **Printers:** Epson TM-T88VII (kitchen, 80mm) + TM-m30III (receipt, 58mm) — Ethernet JetDirect :9100
- **UPS:** APC BX1600C-IN (1600VA) with USB signaling
- **Terminals:** 2+ (tablet + stand / touch AIO)

### Software
- Docker 24+ + Docker Compose plugin v2
- mkcert (for local TLS)
- Git

---

## Installation

### 1. Prepare Server
```bash
# On fresh Ubuntu 24.04
apt update && apt install -y git curl gnupg2
```

### 2. Run Installer
```bash
git clone https://github.com/yashmagar02/pos.git /opt/pos
cd /opt/pos
./install-local.sh
```

The installer will:
- Install Docker, Docker Compose, mkcert
- Clone repo at pinned commit (`912b3df39`)
- Create `config.env` from template — **you must edit it**
- Generate TLS certs with `mkcert` for `pos.local`
- Create Docker networks (`pos2_net`, `pos-network`)
- Build and start all services
- Run database migrations
- Verify API, frontend, and print agent

### 3. Post-Install Configuration
After `install-local.sh` completes:

1. **Register first owner:** Open `https://pos.local/register`
2. **Create print agent:** Settings → Printing → Create Agent → copy token
3. **Update config.env:** Add `PRINT_AGENT_TOKEN`, verify printer IPs
3. **Restart print agent:**
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.local.yml restart print-agent
   ```
4. **Configure printers:** Settings → Printing → Test Kitchen / Test Receipt

---

## Daily Operations

### Start Services
```bash
./start-local.sh
```
- Verifies config and certificates
- Starts all containers
- Runs migrations
- Verifies API and frontend health

### Stop Services
```bash
./stop-local.sh
```
Graceful shutdown with 60s timeout.

### View Logs
```bash
# All services
docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f

# Specific service
docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f back
docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f print-agent
```

---

## Updates

```bash
./update-local.sh
```
- Fetches latest changes
- Prompts for target commit/tag (default: latest `india-pos-development`)
- Rebuilds images
- Runs migrations
- Restarts services
- Verifies health

**Always use pinned commits/tags for production.** Never run on a moving branch.

---

## Health Checks

```bash
./health-check-local.sh
```

Checks:
- Service container status
- API health (`/api/health`)
- Frontend load
- Database connectivity & size
- Redis connectivity
- Print agent status
- Disk & memory usage
- Docker image versions

Run manually or via cron:
```bash
# Every 5 minutes
*/5 * * * * /opt/pos/health-check-local.sh >> /var/log/pos-health.log 2>&1
```

---

## Configuration Reference

### `config.env` (Required)
| Variable | Description | Example |
|----------|-------------|---------|
| `SECRET_KEY` | JWT signing key (32+ chars) | `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `REFRESH_SECRET_KEY` | Refresh token key (different from SECRET_KEY) | `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `PRINT_AGENT_TOKEN` | From Settings → Printing → Create Agent | `abc123...` |
| `KITCHEN_PRINTER_HOST` | Kitchen printer LAN IP | `192.168.10.50` |
| `RECEIPT_PRINTER_HOST` | Receipt printer LAN IP | `192.168.10.51` |
| `PRODUCT_EDITION` | Must be `india` | `india` |

### Optional
| Variable | Description |
|----------|-------------|
| `SMTP_*` | Email for reservations |
| `STRIPE_*` | Online payments |
| `AGE_PUBLIC_KEY` | Backup encryption |

---

## TLS Certificates

### Generate
```bash
mkcert -install
mkcert pos.local "*.pos.local" 192.168.10.10 127.0.0.1 localhost
mkdir -p certs
cp pos.local+*.pem certs/
```

### Client Trust
Each terminal device must trust the mkcert CA:

| Platform | Procedure |
|----------|-----------|
| **Windows** | Copy `rootCA.pem` → Install Certificate → Local Machine → Trusted Root CAs |
| **macOS** | Keychain Access → System → Always Trust |
| **Linux (Chrome)** | Settings → Certificates → Authorities → Import |
| **Android** | Settings → Security → Install CA Certificate |
| **iOS** | AirDrop `.pem` → Settings → VPN & Device Management → Trust |

Verify: `curl https://pos.local/api/health` (no `-k` flag)

---

## Network Architecture

```
                    RESTAURANT LAN
             (No Internet Required for Core Workflow)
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

**Services & Ports (Internal):**
| Service | Port | Purpose |
|---------|------|---------|
| HAProxy | 443/80 | TLS termination, routing |
| Frontend | 80 | Angular (via HAProxy) |
| Backend | 8020 | FastAPI (via HAProxy /api) |
| WS Bridge | 8021 | WebSocket (via HAProxy /ws) |
| PostgreSQL | 5432 | Internal only |
| Redis | 6379 | Internal only |
| Print Agent | — | Polls HAProxy /api, prints to :9100 |

**Firewall:**
- LAN → Server: 443 (HTTPS), 80 (redirect)
- Print Agent → Printers: 9100 (TCP)
- Server → Internet: 443 (optional, for Razorpay/backups)
- **No inbound Internet → Server**

---

## Print Agent

### Configuration
In `config.env`:
```env
PRINT_AGENT_TOKEN=your-token-from-settings
KITCHEN_PRINTER_HOST=192.168.10.50
RECEIPT_PRINTER_HOST=192.168.10.51
```

### Test Print
Settings → Printing → Test Kitchen / Test Receipt / Test Bar

### Dry Run (No Printer)
```env
PRINT_AGENT_DRY_RUN=1
```
Writes output to `tmp/print-agent-last.bin` for inspection.

### Protocols
- **ESC/POS** (default): Thermal printers (Epson TM-T88VII, TM-m30III)
- **Plain text**: Office printers (HP ENVY, etc.) — configure in Settings → Printing

---

## Backup & Restore

### Backup (Daily Cron)
```bash
# /etc/cron.d/pos-backup
0 2 * * * root /opt/pos/backup-local.sh >> /var/log/pos-backup.log 2>&1
```

### Restore
```bash
# List backups
ls -la /backup/pos_*.sql.age

# Restore latest
age -d -i /root/backup-age-key.txt -o /tmp/restore.sql /backup/pos_2026-12-08.sql.age
docker compose -f docker-compose.yml -f docker-compose.local.yml exec -T db psql -U pos pos < /tmp/restore.sql
rm /tmp/restore.sql
```

**RPO:** ≤24 hours (daily snapshot)  
**RTO:** 15-30 minutes

**Note:** Point-in-time recovery (WAL-G) is NOT YET IMPLEMENTED (target: M10).

---

## Offline Operation

### Features Working Without Internet
- ✅ Login, billing, cash settlement
- ✅ Kitchen display, KOT printing
- ✅ Inventory, customers, reports
- ✅ Thermal receipt printing
- ✅ Manual UPI recording (staff verifies in merchant app)
- ✅ Local backups to USB

### Features Requiring Internet
- ❌ Razorpay live payments
- ❌ Cloud backup upload
- ❌ Email (SMTP)
- ❌ WhatsApp notifications
- ❌ Remote access/monitoring
- ❌ Software updates

### Offline UX
- Frontend shows "LAN Mode" banner (non-blocking)
- Razorpay buttons hidden with tooltip
- Print agent continues polling local HAProxy

---

## Troubleshooting

### API Returns 503
```bash
# Check backend logs
docker compose -f docker-compose.yml -f docker-compose.local.yml logs back

# Common causes:
# - Database not ready (wait for health check)
# - SECRET_KEY mismatch between back and ws-bridge
# - Pool exhausted (check DB_POOL_SIZE)
```

### Print Agent Offline
```bash
# Check agent logs
docker compose -f docker-compose.yml -f docker-compose.local.yml logs print-agent

# Verify:
# - PRINT_AGENT_TOKEN matches Settings → Printing
# - Printer IPs reachable from container (ping from container)
# - HAProxy reachable at http://haproxy/api
```

### TLS Certificate Errors
```bash
# Regenerate
mkcert -install
mkcert pos.local "*.pos.local" 192.168.10.10
cp pos.local+*.pem certs/
docker compose -f docker-compose.yml -f docker-compose.local.yml restart haproxy
```

### Database Connection Issues
```bash
# Check PostgreSQL logs
docker compose -f docker-compose.yml -f docker-compose.local.yml logs db

# Verify connectivity
docker compose -f docker-compose.yml -f docker-compose.local.yml exec db pg_isready -U pos -d pos
```

---

## Verification Checklist (Post-Install)

| Check | Command | Expected |
|-------|---------|----------|
| API Health | `curl -sk https://pos.local/api/health` | `{"status":"ok"}` |
| Frontend | `curl -sk https://pos.local/` | Contains "India POS" |
| Print Agent | `curl -sk https://pos.local/api/print-jobs/status` | `agent_online: true` |
| Database | `docker compose ... exec db pg_isready -U pos -d pos` | `accepting connections` |
| Redis | `docker compose ... exec redis redis-cli ping` | `PONG` |
| Print Test | Settings → Printing → Test Receipt | Prints correctly |
| Kitchen Test | Settings → Printing → Test Kitchen | Prints correctly |

---

## Known Limitations (M7a)

| Limitation | Status | Target |
|------------|--------|--------|
| WAL-G / PITR backup | Not implemented | M10 |
| Devanagari on thermal printer | Untested on hardware | M8 validation |
| Automated cert renewal | Manual (mkcert ~2.5 yr) | Future |
| Multi-terminal sync | Not implemented | Future |
| Cash drawer integration | ESC/POS kick command only | M8 |

---

## Support

- **Logs:** `docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f [service]`
- **Shell access:** `docker compose ... exec back bash`
- **Database:** `docker compose ... exec db psql -U pos pos`
- **Documentation:** `docs/architecture/india-pos/`

---

## Next Milestones

| Milestone | Description | Dependencies |
|-----------|-------------|--------------|
| **M8** | LAN printing & hardware integration | Physical printer test |
| **M9** | Restaurant onboarding wizard | M7 complete |
| **M3** | GST data model & calculator | CA approvals (GST-01..08) |

---

**End of Runbook**

*Generated from M7a implementation on branch `india-pos-development` commit `912b3df39`.*
