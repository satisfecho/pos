#!/usr/bin/env bash
# Issue or renew Let's Encrypt certs for **verified** BYOD custom domains (#594).
#
# Fail closed:
#   - Only hostnames returned by `python -m app.list_verified_custom_domains`
#   - Pending / unverified claims never get certs
#   - Requires ACME_ENABLED=1 (or --dry-run to list only)
# Never writes PEMs into git; never exports Let's Encrypt account private keys.
#
# Manual (production edge, e.g. amvara9):
#   cd /development/pos
#   # Optional: source contact from config.env (ACME_EMAIL); default docs use SECURITY.md contact
#   set -a && source config.env && set +a
#   export ACME_ENABLED=1
#   ./scripts/issue-byod-acme-certs.sh
#   ./scripts/issue-byod-acme-certs.sh --dry-run
#   ./scripts/issue-byod-acme-certs.sh menu.customer.com
#
# Cron (UTC daily, after certbot renew for platform certs is fine):
#   20 4 * * * cd /development/pos && ACME_ENABLED=1 ./scripts/issue-byod-acme-certs.sh >>/var/log/pos-byod-acme.log 2>&1
#
# Requires: certbot on the host, config.env, running back + haproxy (+ front serving ACME webroot).

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

DRY_RUN=0
STAGING=0
HOST_FILTER=""

usage() {
  cat <<'EOF'
Usage: issue-byod-acme-certs.sh [--dry-run] [--staging] [hostname]

  --dry-run   List verified hosts and planned certbot/PEM steps; do not call certbot
  --staging   Use Let's Encrypt staging ACME directory
  hostname    Optional single host (must still be ownership-verified in DB)

Env (see config.env.example):
  ACME_ENABLED=1          required unless --dry-run
  ACME_EMAIL              registration contact (default: SECURITY.md report mailbox)
  ACME_WEBROOT            default: <repo>/certbot/www
  ACME_HAPROXY_CERTS      default: <repo>/certbot/haproxy-certs
  ACME_LIVE_DIR           default: /etc/letsencrypt/live
  ACME_COMPOSE_FILES      default: -f docker-compose.yml -f docker-compose.prod.yml
  HAPROXY_CONTAINER       default: pos-haproxy
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --staging) STAGING=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ -n "$HOST_FILTER" ]]; then
        echo "Only one hostname filter is allowed" >&2
        exit 2
      fi
      HOST_FILTER="$1"
      shift
      ;;
  esac
done

if [[ -f config.env ]]; then
  # shellcheck disable=SC1091
  set -a && source config.env && set +a
fi

ACME_EMAIL="${ACME_EMAIL:-ralf.roeber@amvara.de}"
ACME_WEBROOT="${ACME_WEBROOT:-$ROOT/certbot/www}"
ACME_HAPROXY_CERTS="${ACME_HAPROXY_CERTS:-$ROOT/certbot/haproxy-certs}"
ACME_LIVE_DIR="${ACME_LIVE_DIR:-/etc/letsencrypt/live}"
HAPROXY_CONTAINER="${HAPROXY_CONTAINER:-pos-haproxy}"
# shellcheck disable=SC2086
COMPOSE_FILES="${ACME_COMPOSE_FILES:--f docker-compose.yml -f docker-compose.prod.yml}"

if [[ "${ACME_DIRECTORY:-}" == "staging" ]]; then
  STAGING=1
fi

if [[ "$DRY_RUN" -eq 0 && "${ACME_ENABLED:-0}" != "1" && "${ACME_ENABLED:-}" != "true" ]]; then
  echo "ACME_ENABLED is not 1 - refusing to issue certificates (set ACME_ENABLED=1 on the edge, or use --dry-run)." >&2
  exit 1
fi

mkdir -p "$ACME_WEBROOT" "$ACME_HAPROXY_CERTS"

echo "Loading verified BYOD hostnames from DB..."
# shellcheck disable=SC2086
mapfile -t VERIFIED < <(
  docker compose --env-file config.env $COMPOSE_FILES exec -T back \
    python -m app.list_verified_custom_domains
)

if [[ ${#VERIFIED[@]} -eq 0 || -z "${VERIFIED[0]:-}" ]]; then
  # Explicit hostname with empty verified list: refuse (exit 1), not success.
  if [[ -n "$HOST_FILTER" ]]; then
    echo "Refuse ACME: hostname not in verified list: $HOST_FILTER" >&2
    exit 1
  fi
  echo "No verified custom domains - nothing to issue (fail closed)."
  exit 0
fi

TARGETS=()
if [[ -n "$HOST_FILTER" ]]; then
  FILTER_LC="$(printf '%s' "$HOST_FILTER" | tr '[:upper:]' '[:lower:]' | sed 's/\.$//')"
  FOUND=0
  for h in "${VERIFIED[@]}"; do
    [[ -z "$h" ]] && continue
    if [[ "$h" == "$FILTER_LC" ]]; then
      TARGETS+=("$h")
      FOUND=1
      break
    fi
  done
  if [[ "$FOUND" -ne 1 ]]; then
    echo "Refuse ACME: hostname not in verified list: $HOST_FILTER" >&2
    exit 1
  fi
else
  for h in "${VERIFIED[@]}"; do
    [[ -n "$h" ]] && TARGETS+=("$h")
  done
fi

echo "Verified targets (${#TARGETS[@]}): ${TARGETS[*]}"

combine_pem() {
  local host="$1"
  local cert_name="byod-${host}"
  local live="$ACME_LIVE_DIR/$cert_name"
  local out="$ACME_HAPROXY_CERTS/${host}.pem"
  if [[ ! -f "$live/fullchain.pem" || ! -f "$live/privkey.pem" ]]; then
    echo "Missing live cert files for $cert_name under $live" >&2
    return 1
  fi
  # Prefer cat without sudo when readable; operators may need sudo on amvara9.
  if [[ -r "$live/fullchain.pem" && -r "$live/privkey.pem" ]]; then
    cat "$live/fullchain.pem" "$live/privkey.pem" >"$out"
  else
    sudo cat "$live/fullchain.pem" "$live/privkey.pem" >"$out"
  fi
  chmod 600 "$out" 2>/dev/null || true
  echo "Wrote $out"
}

reload_haproxy() {
  if docker exec "$HAPROXY_CONTAINER" kill -HUP 1; then
    echo "Reloaded HAProxy ($HAPROXY_CONTAINER)"
  else
    echo "WARN: could not HUP $HAPROXY_CONTAINER - reload manually after placing PEMs" >&2
  fi
}

CHANGED=0
for host in "${TARGETS[@]}"; do
  # Fail closed: only [a-z0-9.-] FQDN shapes (matches back/app/byod_acme.py)
  if ! [[ "$host" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]]; then
    echo "Refuse unsafe hostname: $host" >&2
    exit 1
  fi
  cert_name="byod-${host}"
  echo "---- $host (cert-name=$cert_name) ----"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "Would: certbot certonly --webroot -w $ACME_WEBROOT -d $host --cert-name $cert_name"
    echo "Would: combine -> $ACME_HAPROXY_CERTS/${host}.pem"
    continue
  fi
  if ! command -v certbot >/dev/null 2>&1; then
    echo "certbot not found on PATH" >&2
    exit 1
  fi
  CERTBOT_ARGS=(
    certonly --webroot
    -w "$ACME_WEBROOT"
    -d "$host"
    --cert-name "$cert_name"
    --email "$ACME_EMAIL"
    --agree-tos
    --non-interactive
    --keep-until-expiring
  )
  if [[ "$STAGING" -eq 1 ]]; then
    CERTBOT_ARGS+=(--staging)
  fi
  certbot "${CERTBOT_ARGS[@]}"
  combine_pem "$host"
  CHANGED=1
done

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "Dry-run complete (no certbot, no PEM write)."
  exit 0
fi

if [[ "$CHANGED" -eq 1 ]]; then
  reload_haproxy
fi
echo "Done."
