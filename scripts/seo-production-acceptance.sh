#!/usr/bin/env bash
# SEO Phase 2 production acceptance gate (#513).
# Wrapper for front/scripts/test-seo-production-acceptance.mjs.
#
# Usage (from repo root, after deploy or against live prod):
#   ./scripts/seo-production-acceptance.sh
#   EXPECTED_COMMIT=$(git rev-parse --short HEAD) ./scripts/seo-production-acceptance.sh
#
# Env forwarded to the Node script:
#   SEO_PROD_HOSTS, SEO_CANONICAL_ORIGIN, EXPECTED_COMMIT, EXPECTED_VERSION,
#   SEO_FEATURE_LIMIT, SEO_RUN_PRERENDER_SMOKE, SEO_SKIP_PRERENDER_SMOKE,
#   SEO_ACCEPTANCE_RETRIES, SEO_ACCEPTANCE_RETRY_MS
#
# Default gate = host checks only (apex + www). Tip-of-tree registry smoke
# (test-seo-prerender.mjs) is opt-in via SEO_RUN_PRERENDER_SMOKE=1.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/front"

# Do not invent EXPECTED_COMMIT from local HEAD: development is often ahead of
# production. Deploy CI sets EXPECTED_COMMIT / EXPECTED_VERSION after ship.
# Optional: SEO_ACCEPTANCE_REQUIRE_RELEASE=1 fills EXPECTED_VERSION from package.json
# (still requires EXPECTED_COMMIT from the caller for a full release pin).
if [[ "${SEO_ACCEPTANCE_REQUIRE_RELEASE:-0}" =~ ^(1|true|yes)$ ]]; then
  if [[ -z "${EXPECTED_VERSION:-}" ]] && [[ -f package.json ]]; then
    EXPECTED_VERSION="$(node -p "require('./package.json').version" 2>/dev/null || true)"
    if [[ -n "${EXPECTED_VERSION:-}" ]]; then
      export EXPECTED_VERSION
    fi
  fi
fi

echo "seo-production-acceptance: EXPECTED_COMMIT=${EXPECTED_COMMIT:-'(unset)'} EXPECTED_VERSION=${EXPECTED_VERSION:-'(unset)'}"
exec node scripts/test-seo-production-acceptance.mjs
