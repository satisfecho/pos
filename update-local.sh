#!/bin/bash
# Update local LAN deployment to a new pinned commit

set -euo pipefail

echo "=== Updating India POS Local LAN Deployment ==="

COMPOSE_FILES="-f docker-compose.yml -f docker-compose.local.yml"

# Get current commit
CURRENT=$(git rev-parse HEAD)
echo "Current commit: $CURRENT"

# Fetch latest
git fetch origin

# Show available tags
echo "Available release tags:"
git tag --list 'v*-india-*' --sort=-v:refname | head -10

echo ""
read -p "Enter target commit SHA or tag (default: latest india-pos-development): " TARGET
TARGET=${TARGET:-origin/india-pos-development}

echo "Updating to: $TARGET"
git checkout "$TARGET"

NEW_COMMIT=$(git rev-parse HEAD)
echo "New commit: $NEW_COMMIT"

if [[ "$CURRENT" == "$NEW_COMMIT" ]]; then
    echo "Already at latest commit. No update needed."
    exit 0
fi

# Rebuild and restart
echo "Rebuilding images..."
docker compose -f docker-compose.yml -f docker-compose.local.yml build --pull

echo "Running migrations..."
docker compose -f docker-compose.yml -f docker-compose.local.yml exec -T back python -m app.migrate

echo "Restarting services..."
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d

echo "Waiting for services..."
sleep 5

# Verify
if curl -sk https://pos.local/api/health | grep -q '"status":"ok"'; then
    echo "✓ Update successful! API healthy."
else
    echo "✗ Update failed - API health check failed"
    exit 1
fi

echo ""
echo "=== Update Complete ==="
echo "New version: $NEW_COMMIT"
echo "Logs: docker compose -f docker-compose.yml -f docker-compose.local.yml logs -f"
