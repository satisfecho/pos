#!/usr/bin/env bash
# Guarded host watchdog for amvara9: if the public edge (pos-haproxy) or core app
# containers are missing/stopped after an interrupted deploy, run recovery.
# Skips while a fresh deploy lock exists so it does not fight deploy-amvara9.sh.
#
# Usage:
#   ./scripts/watchdog-amvara9-app-tier.sh
#   ./scripts/watchdog-amvara9-app-tier.sh --status
#
# Cron (every 5 min) on amvara9:
#   */5 * * * * cd /development/pos && ./scripts/watchdog-amvara9-app-tier.sh >>/var/log/pos-app-tier-watchdog.log 2>&1
#
# Distinct from scripts/watchdog-pos-cursor-loop.sh (agent loop / git-sync).
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1

COMPOSE_OPTS="--env-file config.env -f docker-compose.yml -f docker-compose.prod.yml"
if [ -f .secrets ]; then
  COMPOSE_OPTS="--env-file config.env --env-file .secrets -f docker-compose.yml -f docker-compose.prod.yml"
fi

DEPLOY_LOCK_FILE="${DEPLOY_LOCK_FILE:-$ROOT/tmp/pos-deploy-amvara9.lock}"
LOCK_MAX_AGE_SEC="${DEPLOY_LOCK_MAX_AGE_SEC:-2700}"
WATCH_LOG="${POS_APP_TIER_WATCHDOG_LOG:-/var/log/pos-app-tier-watchdog.log}"
RECOVER_SCRIPT="$ROOT/scripts/recover-amvara9-app-tier.sh"
STATUS_ONLY=0
AUTO_RECOVER="${POS_APP_TIER_AUTO_RECOVER:-1}"

for arg in "$@"; do
  case "$arg" in
    --status | -s) STATUS_ONLY=1 ;;
    -h | --help)
      sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
  esac
done

ts() { date -u '+%Y-%m-%dT%H:%M:%SZ'; }

log_msg() {
  local line
  line="$(ts) $*"
  echo "$line"
  mkdir -p "$(dirname "$WATCH_LOG")" 2>/dev/null || true
  echo "$line" >>"$WATCH_LOG" 2>/dev/null || true
}

deploy_lock_fresh() {
  [ -f "$DEPLOY_LOCK_FILE" ] || return 1
  local now mtime age
  now="$(date +%s)"
  mtime="$(stat -c %Y "$DEPLOY_LOCK_FILE" 2>/dev/null || stat -f %m "$DEPLOY_LOCK_FILE" 2>/dev/null || echo 0)"
  age=$((now - mtime))
  [ "$age" -lt "$LOCK_MAX_AGE_SEC" ]
}

container_running() {
  local name="$1"
  docker ps --format '{{.Names}}' 2>/dev/null | grep -qx "$name"
}

app_tier_ok() {
  container_running pos-haproxy && container_running pos-back && container_running pos-front
}

if [ ! -f config.env ]; then
  log_msg "SKIP: no config.env (not a production checkout?)"
  exit 0
fi

# Only act on hosts that look like the prod compose project (haproxy published 80/443
# or containers already exist). Virgin hosts with nothing running are left alone.
if ! docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qE '^pos-(haproxy|back|front|postgres)$'; then
  log_msg "SKIP: no pos-* containers present"
  exit 0
fi

if deploy_lock_fresh; then
  log_msg "OK: deploy in progress (fresh lock at $DEPLOY_LOCK_FILE); not intervening"
  [ "$STATUS_ONLY" -eq 1 ] && exit 0
  exit 0
fi

if app_tier_ok; then
  log_msg "OK: pos-haproxy, pos-back, pos-front running"
  exit 0
fi

log_msg "ALERT: app tier incomplete (haproxy/back/front). ps excerpt:"
docker compose $COMPOSE_OPTS ps 2>/dev/null | head -40 | while read -r line; do log_msg "  $line"; done || true

if [ "$STATUS_ONLY" -eq 1 ]; then
  exit 1
fi

if [ "$AUTO_RECOVER" != "1" ]; then
  log_msg "AUTO_RECOVER=0: not calling recover-amvara9-app-tier.sh"
  exit 1
fi

log_msg "Running recover-amvara9-app-tier.sh (FORCE_RECOVER=1)..."
if FORCE_RECOVER=1 bash "$RECOVER_SCRIPT"; then
  log_msg "Recovery succeeded"
  exit 0
fi
log_msg "Recovery FAILED"
exit 1
