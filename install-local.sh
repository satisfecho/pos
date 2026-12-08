#!/bin/bash
# One-time local LAN installation script for India POS
# Run once on a fresh Ubuntu 24.04 server to prepare the environment.

set -euo pipefail

echo "=== India POS Local LAN Installation ==="
echo ""

# -----------------------------------------------------------------------------
# 1. System requirements check
# -----------------------------------------------------------------------------
echo "[1/7] Checking system requirements..."

# Check Ubuntu version
if ! grep -q "Ubuntu 24.04" /etc/os-release 2>/dev/null; then
    echo "  WARNING: This script is tested on Ubuntu 24.04 LTS."
    echo "  Your OS: $(grep PRETTY_NAME /etc/os-release | cut -d= -f2 | tr -d '\"')"
    read -p "  Continue anyway? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "  Installing Docker..."
    curl -fsSL https://get.docker.com | sh
    usermod -aG docker "$USER"
    echo "  Docker installed. You may need to log out and back in for group changes."
else
    echo "  Docker: $(docker --version)"
fi

# Check Docker Compose plugin
if ! docker compose version &> /dev/null; then
    echo "  Installing Docker Compose plugin..."
    apt-get update && apt-get install -y docker-compose-plugin
else
    echo "  Docker Compose: $(docker compose version)"
fi

# Check mkcert
if ! command -v mkcert &> /dev/null; then
    echo "  Installing mkcert..."
    ARCH=$(uname -m)
    if [[ "$ARCH" == "x86_64" ]]; then
        MKCERT_URL="https://dl.filippo.io/mkcert/latest?for=linux/amd64"
    elif [[ "$ARCH" == "aarch64" ]]; then
        MKCERT_URL="https://dl.filippo.io/mkcert/latest?for=linux/arm64"
    else
        echo "  Unsupported architecture: $ARCH. Install mkcert manually."
        exit 1
    fi
    curl -JLO "$MKCERT_URL"
    install mkcert-v*-linux-* /usr/local/bin/mkcert
    rm -f mkcert-v*-linux-*
    echo "  mkcert installed."
else
    echo "  mkcert: $(mkcert -version 2>&1 | head -1)"
fi

# -----------------------------------------------------------------------------
# 2. Project setup
# -----------------------------------------------------------------------------
echo ""
echo "[2/7] Setting up project directory..."

REPO_URL="https://github.com/yashmagar02/pos.git"
PROJECT_DIR="/opt/pos"

if [[ -d "$PROJECT_DIR" ]]; then
    echo "  Project directory exists. Updating..."
    cd "$PROJECT_DIR"
    git fetch origin
else
    echo "  Cloning repository..."
    git clone "$REPO_URL" "$PROJECT_DIR"
    cd "$PROJECT_DIR"
fi

# Use pinned commit for reproducible installation
PINNED_COMMIT="912b3df39"
echo "  Checking out pinned commit: $PINNED_COMMIT"
git fetch origin
git checkout "$PINNED_COMMIT"

# -----------------------------------------------------------------------------
# 3. Configuration
# -----------------------------------------------------------------------------
echo ""
echo "[3/7] Configuring environment..."

if [[ ! -f config.env ]]; then
    cp config.env.local.example config.env
    echo "  Created config.env from template."
    echo "  IMPORTANT: Edit config.env with your settings:"
    echo "    - PRINT_AGENT_TOKEN (from Settings → Printing after first login)"
    echo "    - KITCHEN_PRINTER_HOST, RECEIPT_PRINTER_HOST (your printer IPs)"
    echo "    - SECRET_KEY, REFRESH_SECRET_KEY (generate with: python3 -c \"import secrets; print(secrets.token_urlsafe(32))\")"
    read -p "  Press Enter to edit config.env now, or Ctrl+C to abort: "
    ${EDITOR:-nano} config.env
else
    echo "  config.env already exists."
fi

# -----------------------------------------------------------------------------
# 4. TLS Certificates (mkcert)
# -----------------------------------------------------------------------------
echo ""
echo "[4/7] Setting up local TLS certificates..."

# Get LAN IP for SAN
LAN_IP=$(ip route get 1.1.1.1 2>/dev/null | awk '{print $7; exit}')
if [[ -z "$LAN_IP" ]]; then
    LAN_IP="192.168.10.10"
    echo "  Could not auto-detect LAN IP. Using default: $LAN_IP"
else
    echo "  Detected LAN IP: $LAN_IP"
fi

if [[ ! -f certs/pos.local.pem || ! -f certs/pos.local-key.pem ]]; then
    echo "  Generating certificates for pos.local..."
    mkcert -install
    mkcert pos.local "*.pos.local" "$LAN_IP" 127.0.0.1 localhost
    mkdir -p certs
    cp pos.local+*.pem certs/
    echo "  Certificates generated and copied to ./certs/"
else
    echo "  Certificates already exist."
fi

# -----------------------------------------------------------------------------
# 5. Network preparation
# -----------------------------------------------------------------------------
echo ""
echo "[5/7] Preparing Docker networks..."

# Create external network for print agent if not exists
if ! docker network ls --format '{{.Name}}' | grep -q '^pos-network$'; then
    docker network create pos-network --driver bridge
    echo "  Created pos-network."
else
    echo "  pos-network already exists."
fi

# Create external network for main services if not exists
if ! docker network ls --format '{{.Name}}' | grep -q '^pos2_net$'; then
    docker network create pos2_net --driver bridge
    echo "  Created pos2_net."
else
    echo "  pos2_net already exists."
fi

# -----------------------------------------------------------------------------
# 6. Build and start
# -----------------------------------------------------------------------------
echo ""
echo "[6/7] Building and starting services..."

# Build images
docker compose -f docker-compose.yml -f docker-compose.local.yml build --pull

# Start services
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d

# Wait for services to be healthy
echo "  Waiting for services to be healthy..."
sleep 10

# Run migrations
echo "  Running database migrations..."
docker compose -f docker-compose.yml -f docker-compose.local.yml exec -T back python -m app.migrate

# -----------------------------------------------------------------------------
# 7. Verification
# -----------------------------------------------------------------------------
echo ""
echo "[7/7] Verifying installation..."

# Check API health
if curl -sk https://pos.local/api/health | grep -q '"status":"ok"'; then
    echo "  ✓ API health check passed"
else
    echo "  ✗ API health check failed"
    echo "  Check logs: docker compose -f docker-compose.yml -f docker-compose.local.yml logs back"
fi

# Check HAProxy
if curl -sk https://pos.local/ | grep -q "India POS"; then
    echo "  ✓ Frontend accessible at https://pos.local"
else
    echo "  ✗ Frontend check failed"
fi

# Check print agent
if curl -sk https://pos.local/api/print-jobs/status | grep -q "agent_online"; then
    echo "  ✓ Print agent connected"
else
    echo "  ⚠ Print agent not yet online (create agent in Settings → Printing)"
fi

echo ""
echo "=== Installation Complete ==="
echo ""
echo "Access the POS at: https://pos.local"
echo "  (Add 'pos.local' to /etc/hosts or router DNS pointing to this server's LAN IP)"
echo ""
echo "Next steps:"
echo "  1. Open https://pos.local/register and create the first owner account"
echo "  2. Go to Settings → Printing → Create Agent, copy token to config.env"
echo "  3. Restart print agent: docker compose -f docker-compose.yml -f docker-compose.local.yml restart print-agent"
echo "  4. Configure printers in Settings → Printing"
echo "  5. Test print: Settings → Printing → Test Receipt / Test Kitchen"
echo ""
echo "Logs: docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f"
echo "Stop:  ./stop-local.sh"
echo "Update: ./update-local.sh"
