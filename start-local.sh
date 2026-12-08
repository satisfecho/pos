#!/bin/bash
# Start local LAN deployment

set -euo pipefail

echo "=== Starting India POS Local LAN Deployment ==="

COMPOSE_FILES="-f docker-compose.yml -f docker-compose.local.yml"

# Check config
if [[ ! -f config.env ]]; then
    echo "ERROR: config.env not found. Run ./install-local.sh first."
    exit 1
fi

# Check TLS certs
if [[ ! -f certs/pos.local.pem || ! -f certs/pos.local-key.pem ]]; then
    echo "ERROR: TLS certificates not found. Run ./install-local.sh first."
    exit 1
fi

echo "Starting services..."
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d

echo "Waiting for services to be healthy..."
sleep 5

# Run migrations (idempotent)
docker compose -f docker-compose.yml -f docker-compose.local.yml exec -T back python -m app.migrate

# Verify
echo "Verifying services..."
if curl -sk https://pos.local/api/health | grep -q '"status":"ok"'; then
    echo "✓ API healthy"
else
    echo "✗ API health check failed"
    exit 1
fi

if curl -sk https://pos.local/ | grep -q "India POS"; then
    echo "✓ Frontend accessible"
else
    echo "✗ Frontend check failed"
    exit 1
fi

echo ""
echo "=== India POS is running ==="
echo "Access at: https://pos.local"
echo "Logs: docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f"
