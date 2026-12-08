#!/bin/bash
# Graceful shutdown for local LAN deployment

set -euo pipefail

echo "=== Stopping India POS Local LAN Deployment ==="

COMPOSE_FILES="-f docker-compose.yml -f docker-compose.local.yml"

echo "Stopping services gracefully (60s timeout)..."
docker compose $COMPOSE_FILES down --timeout 60

echo "Services stopped."
echo ""
echo "To start again: ./start-local.sh"
echo "To remove volumes (DATA LOSS): docker compose -f docker-compose.yml -f docker-compose.local.yml down -v"
