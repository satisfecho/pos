#!/usr/bin/env bash
# Static checks for #618 deploy fail-closed / recovery helpers (no Docker required).
# Usage: ./scripts/test-deploy-amvara9-recovery.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
fail=0

check() {
  local desc="$1"
  shift
  if "$@"; then
    echo "PASS: $desc"
  else
    echo "FAIL: $desc"
    fail=1
  fi
}

check "bash -n deploy-amvara9.sh" bash -n scripts/deploy-amvara9.sh
check "bash -n recover-amvara9-app-tier.sh" bash -n scripts/recover-amvara9-app-tier.sh
check "bash -n watchdog-amvara9-app-tier.sh" bash -n scripts/watchdog-amvara9-app-tier.sh

check "deploy script mentions APP_TIER_CRITICAL" \
  grep -q 'APP_TIER_CRITICAL=1' scripts/deploy-amvara9.sh
check "deploy script traps EXIT" \
  grep -q 'trap on_deploy_exit EXIT' scripts/deploy-amvara9.sh
check "deploy defers haproxy force-rm until up failure" \
  grep -q 'force-removing pos-haproxy' scripts/deploy-amvara9.sh
check "deploy does not unconditional force-rm before migrate" \
  bash -c '! grep -n "Force-remove haproxy container if present" scripts/deploy-amvara9.sh'

check "workflow has deploy_stack id" \
  grep -q 'id: deploy_stack' .github/workflows/deploy-amvara9.yml
check "workflow has recover step on failure" \
  grep -q 'Recover app tier if deploy step failed' .github/workflows/deploy-amvara9.yml
check "workflow uses ConnectTimeout" \
  grep -q 'ConnectTimeout=30' .github/workflows/deploy-amvara9.yml

# Simulate lock freshness gate used by recover (mtime age).
tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT
lock="$tmpdir/pos-deploy-amvara9.lock"
echo "pid=1" >"$lock"
# Fresh lock should skip when FORCE_RECOVER unset — exercise age math only.
now="$(date +%s)"
mtime="$(stat -c %Y "$lock" 2>/dev/null || stat -f %m "$lock")"
age=$((now - mtime))
check "fresh lock age is under 2700s" test "$age" -lt 2700

if [ "$fail" -ne 0 ]; then
  echo "test-deploy-amvara9-recovery: FAILED"
  exit 1
fi
echo "test-deploy-amvara9-recovery: OK"
exit 0
