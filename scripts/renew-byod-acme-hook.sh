#!/usr/bin/env bash
# Certbot deploy/renew hook: combine renewed BYOD lineages into HAProxy PEMs (#594).
#
# Install (once on amvara9), e.g. in /etc/letsencrypt/renewal-hooks/deploy/:
#   ln -sf /development/pos/scripts/renew-byod-acme-hook.sh \
#     /etc/letsencrypt/renewal-hooks/deploy/pos-byod-acme.sh
#
# Certbot sets RENEWED_LINEAGE to the live dir (…/live/<cert-name>).
# Only lineages named byod-<hostname> are processed; platform satisfecho.de is ignored.
# Hostnames must still appear in the verified DB list (fail closed).

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f config.env ]]; then
  # shellcheck disable=SC1091
  set -a && source config.env && set +a
fi

ACME_HAPROXY_CERTS="${ACME_HAPROXY_CERTS:-$ROOT/certbot/haproxy-certs}"
HAPROXY_CONTAINER="${HAPROXY_CONTAINER:-pos-haproxy}"
# shellcheck disable=SC2086
COMPOSE_FILES="${ACME_COMPOSE_FILES:--f docker-compose.yml -f docker-compose.prod.yml}"

LINEAGE="${RENEWED_LINEAGE:-}"
if [[ -z "$LINEAGE" ]]; then
  echo "renew-byod-acme-hook: RENEWED_LINEAGE unset - nothing to do"
  exit 0
fi

base="$(basename "$LINEAGE")"
case "$base" in
  byod-*)
    host="${base#byod-}"
    ;;
  *)
    echo "renew-byod-acme-hook: skip non-BYOD lineage $base"
    exit 0
    ;;
esac

if ! [[ "$host" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]]; then
  echo "renew-byod-acme-hook: refuse unsafe hostname from lineage: $host" >&2
  exit 1
fi

# Fail closed: still ownership-verified in DB
# shellcheck disable=SC2086
if ! docker compose --env-file config.env $COMPOSE_FILES exec -T back \
  python -m app.list_verified_custom_domains | grep -Fxq "$host"; then
  echo "renew-byod-acme-hook: refuse PEM for unverified host $host" >&2
  exit 1
fi

mkdir -p "$ACME_HAPROXY_CERTS"
out="$ACME_HAPROXY_CERTS/${host}.pem"
if [[ -r "$LINEAGE/fullchain.pem" && -r "$LINEAGE/privkey.pem" ]]; then
  cat "$LINEAGE/fullchain.pem" "$LINEAGE/privkey.pem" >"$out"
else
  sudo cat "$LINEAGE/fullchain.pem" "$LINEAGE/privkey.pem" >"$out"
fi
chmod 600 "$out" 2>/dev/null || true
echo "renew-byod-acme-hook: wrote $out"
docker exec "$HAPROXY_CONTAINER" kill -HUP 1 || \
  echo "renew-byod-acme-hook: WARN could not HUP $HAPROXY_CONTAINER" >&2
