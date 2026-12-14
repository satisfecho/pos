#!/usr/bin/env bash
# Best-effort restore of the amvara9 app tier (front, back, haproxy, ws-bridge).
# Use when deploy stopped the app tier and exited before a successful `compose up -d`,
# or when pos-haproxy / app containers are missing/stopped while db/redis are healthy.
#
# Usage (on amvara9, from repo root e.g. /development/pos):
#   bash scripts/recover-amvara9-app-tier.sh
#
# Env:
#   DEPLOY_LOCK_FILE  — path written by deploy-amvara9.sh (default ./tmp/pos-deploy-amvara9.lock)
#   FORCE_RECOVER=1   — run even if a fresh deploy lock exists
#
# Does not touch PostgreSQL data. Keeps db/redis up. No secrets required beyond config.env.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

COMPOSE_OPTS="--env-file config.env -f docker-compose.yml -f docker-compose.prod.yml"
if [ -f .secrets ]; then
  COMPOSE_OPTS="--env-file config.env --env-file .secrets -f docker-compose.yml -f docker-compose.prod.yml"
fi

DEPLOY_LOCK_FILE="${DEPLOY_LOCK_FILE:-$ROOT/tmp/pos-deploy-amvara9.lock}"
FORCE_RECOVER="${FORCE_RECOVER:-0}"
LOCK_MAX_AGE_SEC="${DEPLOY_LOCK_MAX_AGE_SEC:-2700}"

if [ -f "$DEPLOY_LOCK_FILE" ] && [ "$FORCE_RECOVER" != "1" ]; then
  now="$(date +%s)"
  # Prefer mtime; lock may lack a parseable started_utc.
  if mtime="$(stat -c %Y "$DEPLOY_LOCK_FILE" 2>/dev/null || stat -f %m "$DEPLOY_LOCK_FILE" 2>/dev/null)"; then
    age=$((now - mtime))
    if [ "$age" -lt "$LOCK_MAX_AGE_SEC" ]; then
      echo "recover-amvara9-app-tier: deploy lock present and fresh (${age}s < ${LOCK_MAX_AGE_SEC}s); skip (set FORCE_RECOVER=1 to override)."
      exit 0
    fi
    echo "recover-amvara9-app-tier: deploy lock stale (${age}s); proceeding with recovery."
  fi
fi

if [ ! -f config.env ]; then
  echo "::error::recover-amvara9-app-tier: config.env missing in $ROOT"
  exit 1
fi

echo "recover-amvara9-app-tier: ensuring db/redis then app tier up -d..."
docker compose $COMPOSE_OPTS up -d db redis
# Force-remove stuck haproxy name only when container exists but is not running
# (compose up can fail on name conflict after an interrupted deploy).
if docker ps -a --format '{{.Names}} {{.State}}' 2>/dev/null | grep -E '^pos-haproxy ' | grep -vq ' running'; then
  echo "recover-amvara9-app-tier: removing non-running pos-haproxy to clear name/port binds..."
  docker rm -f pos-haproxy 2>/dev/null || true
  sleep 2
fi

if ! docker compose $COMPOSE_OPTS up -d --remove-orphans; then
  echo "recover-amvara9-app-tier: first up failed; force-rm haproxy and retry..."
  docker rm -f pos-haproxy 2>/dev/null || true
  sleep 3
  docker compose $COMPOSE_OPTS up -d --remove-orphans
fi

echo "recover-amvara9-app-tier: compose ps:"
docker compose $COMPOSE_OPTS ps || true

missing=0
for name in pos-haproxy pos-back pos-front; do
  if ! docker ps --format '{{.Names}}' 2>/dev/null | grep -qx "$name"; then
    echo "::error::recover-amvara9-app-tier: expected running container missing: $name"
    missing=1
  fi
done
if [ "$missing" -ne 0 ]; then
  exit 1
fi

echo "recover-amvara9-app-tier: app-tier containers are running."
exit 0
