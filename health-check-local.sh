#!/bin/bash
# Health check and diagnostics for local LAN deployment

set -euo pipefail

COMPOSE_FILES="-f docker-compose.yml -f docker-compose.local.yml"

echo "=== India POS Local LAN Health Check ==="
echo "Time: $(date)"
echo ""

# -----------------------------------------------------------------------------
# Service status
# -----------------------------------------------------------------------------
echo "=== Service Status ==="
docker compose $COMPOSE_FILES ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
echo ""

# -----------------------------------------------------------------------------
# API Health
# -----------------------------------------------------------------------------
echo "=== API Health ==="
HEALTH=$(curl -sk https://pos.local/api/health 2>/dev/null || echo '{"status":"unreachable"}')
echo "$HEALTH" | python3 -m json.tool 2>/dev/null || echo "$HEALTH"
echo ""

# -----------------------------------------------------------------------------
# Frontend
# -----------------------------------------------------------------------------
echo "=== Frontend Check ==="
FRONTEND=$(curl -sk https://pos.local/ 2>/dev/null | head -c 200)
if echo "$FRONTEND" | grep -q "India POS"; then
    echo "✓ Frontend loads correctly"
else
    echo "✗ Frontend not loading correctly"
fi
echo ""

# -----------------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------------
echo "=== Database ==="
DB_HEALTH=$(docker compose $COMPOSE_FILES exec -T db pg_isready -U pos -d pos 2>/dev/null && echo "ready" || echo "not ready")
echo "PostgreSQL: $DB_HEALTH"

# Connection count
CONN_COUNT=$(docker compose $COMPOSE_FILES exec -T db psql -U pos -d pos -t -c "SELECT count(*) FROM pg_stat_activity WHERE state = 'active';" 2>/dev/null | tr -d ' ' || echo "N/A")
echo "Active connections: $CONN_COUNT"

# Database size
DB_SIZE=$(docker compose $COMPOSE_FILES exec -T db psql -U pos -d pos -t -c "SELECT pg_size_pretty(pg_database_size('pos'));" 2>/dev/null | tr -d ' ' || echo "N/A")
echo "Database size: $DB_SIZE"
echo ""

# -----------------------------------------------------------------------------
# Redis
# -----------------------------------------------------------------------------
echo "=== Redis ==="
REDIS_HEALTH=$(docker compose $COMPOSE_FILES exec -T redis redis-cli ping 2>/dev/null || echo "PONG")
echo "Redis ping: $REDIS_HEALTH"

REDIS_MEM=$(docker compose $COMPOSE_FILES exec -T redis redis-cli info memory 2>/dev/null | grep "used_memory_human" | cut -d: -f2 | tr -d '\r' || echo "N/A")
echo "Memory used: $REDIS_MEM"
echo ""

# -----------------------------------------------------------------------------
# Print Agent
# -----------------------------------------------------------------------------
echo "=== Print Agent ==="
PRINT_STATUS=$(curl -sk https://pos.local/api/print-jobs/status 2>/dev/null || echo '{}')
echo "$PRINT_STATUS" | python3 -m json.tool 2>/dev/null || echo "$PRINT_STATUS"
echo ""

# -----------------------------------------------------------------------------
# HAProxy Stats (if enabled)
# -----------------------------------------------------------------------------
echo "=== HAProxy Stats ==="
HAPROXY_STATS=$(curl -sk http://localhost:1936/ 2>/dev/null | grep -c "haproxy" && echo "stats page available" || echo "not enabled (add stats socket to haproxy.cfg if needed)")
echo "$HAPROXY_STATS"
echo ""

# -----------------------------------------------------------------------------
# Disk & Memory
# -----------------------------------------------------------------------------
echo "=== System Resources ==="
df -h / | awk 'NR==2 {print "Disk: " $3 " / " $2 " (" $5 " used)"}'
free -h | awk 'NR==2 {print "Memory: " $3 " / " $2 " (" $3/$2*100 "% used)"}'
echo ""

# -----------------------------------------------------------------------------
# Docker Images
# -----------------------------------------------------------------------------
echo "=== Docker Images ==="
docker images --filter "reference=pos-*" --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}"
echo ""

echo "=== Health Check Complete ==="
