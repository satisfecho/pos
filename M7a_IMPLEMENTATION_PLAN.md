# M7a — Local LAN Deployment Implementation Plan

## Current Architecture Summary

**Existing services (base docker-compose.yml):**
- `db` - PostgreSQL 18 on internal network (port 5432)
- `redis` - Redis 7 on internal network (port 6379)
- `back` - FastAPI on port 8020 (exposed internally)
- `ws-bridge` - WebSocket bridge on port 8021 (exposed internally)
- `front` - Angular on port 4200 (exposed internally)
- `haproxy` - HAProxy on ports 4202/80/443 (exposed externally)

**Network:** `pos2_net` (shared bridge network)

**Routing (haproxy.cfg):**
- `/ws` → `ws-bridge:8021` (WebSocket)
- `/api` → `back:8020` (FastAPI)
- `/` → `front:80` (Angular)

**Print Agent:**
- Currently runs on host network with `PRINT_AGENT_API_BASE=https://pos.local/api`
- Needs to run on shared Docker network with `http://haproxy/api`

## M7a Implementation Plan

### 1. Create `docker-compose.local.yml` (New)
- Extends base `docker-compose.yml`
- Adds local-specific overrides:
  - HAProxy uses local TLS certs (`pos.local`)
  - Frontend uses relative URLs
  - Backend/ws-bridge: `PRODUCTION=false` (allow placeholders)
  - Add `pos-network` for print agent (shared bridge)
  - Print agent service on shared network
  - Local TLS cert mount
  - Environment-specific overrides

### 2. HAProxy Local Configuration
- Use existing `haproxy.cfg` (already routes `/api`, `/ws`, `/`)
- Add TLS termination with local certs (`pos.local`)
- Ensure HTTP→HTTPS redirect

### 3. Local TLS Configuration
- Use `mkcert` for `pos.local` + `*.pos.local` + LAN IP
- Mount certs at `./certs/`

### 4. Print Agent Integration
- Add `print-agent` service on `pos-network` (shared bridge)
- Use `http://haproxy/api` (internal HTTP, HAProxy terminates TLS)
- Environment variables from local config

### 3. Environment Configuration
- `config.env.local.example` - Local LAN template
- `config.env` - Generated/edited by user

### 4. Scripts
- `install-local.sh` - One-time setup
- `start-local.sh` - Start stack
- `stop-local.sh` - Graceful shutdown
- `update-local.sh` - Update with pinned commit
- `health-check.sh` - Verify all services

### 5. Health Checks & Diagnostics
- HAProxy stats endpoint
- Service health endpoints
- Print agent status
- Connectivity tests

### 6. Documentation
- `LOCAL_DEPLOYMENT.md` - Runbook
- Updated milestone traceability

## Implementation Order

1. Create `docker-compose.local.yml`
2. Create local environment template `config.env.local.example`
3. Create local TLS setup with mkcert
4. Add print-agent service to compose
5. Create startup/shutdown scripts
6. Create health check script
6. Write documentation `LOCAL_DEPLOYMENT.md`
7. Test in clean environment
7. Commit and push

## Open Items / Dependencies

- **External dependencies:** mkcert, Docker, Docker Compose
- **Hardware prerequisites:** Server, network, printers (for testing)
- **GST-01..08:** Remain pending CA approval - NOT blocking this milestone

Let's start implementing.
