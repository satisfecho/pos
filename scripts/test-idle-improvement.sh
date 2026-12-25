#!/usr/bin/env bash
# Regression: idle-improvement picker (#673). Fixture stamps + fake gh skips.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/idle-improvement.sh
source "$ROOT/scripts/lib/idle-improvement.sh"

fail() { echo "FAIL: $*" >&2; exit 1; }

# --- picker: oldest stamp wins; tie prefers 019 then 016 ---
[[ "$(idle_pick_oldest 008:100 015:500 014:200)" == "015" ]] || fail "oldest 015"
[[ "$(idle_pick_oldest 019:1000 016:1000)" == "019" ]] || fail "tie prefers 019"
[[ "$(idle_pick_oldest 008:50)" == "008" ]] || fail "single candidate"
[[ "$(idle_pick_oldest)" == "" ]] || fail "empty pick"

TMP="${TMPDIR:-/tmp}/pos-test-idle-improve-$$"
mkdir -p "$TMP/agents2/tasks" \
  "$TMP/agents2/008-enhancement-reviewer" \
  "$TMP/agents2/014-console-reviewer" \
  "$TMP/agents2/015-code-reviewer" \
  "$TMP/agents2/016-security-police" \
  "$TMP/agents2/018-design-reviewer" \
  "$TMP/agents2/019-code-scanning-fixer" \
  "$TMP/agents2/021-idle-improvement" \
  "$TMP/scripts/lib"
trap 'rm -rf "$TMP"' EXIT

cp "$ROOT/scripts/lib/idle-improvement.sh" "$TMP/scripts/lib/idle-improvement.sh"
cp "$ROOT/scripts/idle-improvement-preflight.sh" "$TMP/scripts/idle-improvement-preflight.sh"
chmod +x "$TMP/scripts/idle-improvement-preflight.sh"

# Old stamps so min-hours (24) is satisfied.
OLD="2026-01-01T00:00:00Z"
for d in 008-enhancement-reviewer 014-console-reviewer 015-code-reviewer \
         016-security-police 018-design-reviewer 019-code-scanning-fixer; do
  printf '%s | fixture\n' "$OLD" >"$TMP/agents2/${d}/time-of-last-review.txt"
done
# 015 is oldest among live candidates once 019 has no alerts.
printf '%s | fixture\n' "2025-06-01T00:00:00Z" >"$TMP/agents2/015-code-reviewer/time-of-last-review.txt"

run_pre() {
  local ctx="$TMP/digest.txt"
  POS_REPO_ROOT="$TMP" IDLE_IMPROVE_SKIP_GH=1 IDLE_FAKE_019_OPEN=0 \
    AGENT_IDLE_IMPROVE_INTERVAL_HOURS=6 AGENT_IDLE_REVIEWER_MIN_HOURS=24 \
    AGENT_IDLE_SKIP_RECENT_MINUTES=30 \
    bash "$TMP/scripts/idle-improvement-preflight.sh" "$ctx" >/dev/null
  grep -E '^G673_' "$ctx"
}

# Empty queue -> pick 015 (oldest, 019 ineligible without alerts)
out=$(run_pre)
echo "$out" | grep -q '^G673_RUN=1$' || fail "empty queue should run: $out"
echo "$out" | grep -q '^G673_PICK=015$' || fail "expected pick 015: $out"

# Actionable FEAT blocks idle
printf '# feat\n' >"$TMP/agents2/tasks/FEAT-1-20261224-0000-busy.md"
out=$(run_pre)
echo "$out" | grep -q '^G673_RUN=0$' || fail "actionable FEAT should skip"
echo "$out" | grep -q '^G673_REASON=queue_busy$' || fail "reason queue_busy: $out"
rm -f "$TMP/agents2/tasks/FEAT-1-20261224-0000-busy.md"

# Parked waiting FEAT does not block
cat >"$TMP/agents2/tasks/FEAT-468-20261201-0000-parked.md" <<'EOF'
# parked
## Status
- **Waiting for human**
- **Waiting notice posted:** 2026-12-01T03:49:56Z
EOF
out=$(run_pre)
echo "$out" | grep -q '^G673_RUN=1$' || fail "parked FEAT must not block idle: $out"
rm -f "$TMP/agents2/tasks/FEAT-468-20261201-0000-parked.md"

# WIP blocks
printf '# wip\n' >"$TMP/agents2/tasks/WIP-1-20261224-0000-busy.md"
out=$(run_pre)
echo "$out" | grep -q '^G673_REASON=queue_busy$' || fail "WIP should busy: $out"
rm -f "$TMP/agents2/tasks/WIP-1-20261224-0000-busy.md"

# Hard-skip 015 -> next oldest eligible (all others same OLD stamp; tie -> 016)
printf '%s | fixture\n' "$OLD" >"$TMP/agents2/015-code-reviewer/time-of-last-review.txt"
out=$(
  POS_REPO_ROOT="$TMP" IDLE_IMPROVE_SKIP_GH=1 IDLE_FAKE_OPEN_015=1 IDLE_FAKE_019_OPEN=0 \
    bash "$TMP/scripts/idle-improvement-preflight.sh" "$TMP/digest.txt" >/dev/null
  grep -E '^G673_' "$TMP/digest.txt"
)
echo "$out" | grep -q '^G673_PICK=016$' || fail "015 skip should pick 016: $out"

# Interval: recent idle stamp
printf '%s | idle\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >"$TMP/agents2/021-idle-improvement/time-of-last-review.txt"
out=$(run_pre)
echo "$out" | grep -q '^G673_REASON=interval$' || fail "interval wait: $out"
: >"$TMP/agents2/021-idle-improvement/time-of-last-review.txt"

# Disabled
out=$(
  POS_REPO_ROOT="$TMP" IDLE_IMPROVE_SKIP_GH=1 AGENT_IDLE_IMPROVE=0 \
    bash "$TMP/scripts/idle-improvement-preflight.sh" "$TMP/digest.txt" >/dev/null
  grep -E '^G673_' "$TMP/digest.txt"
)
echo "$out" | grep -q '^G673_REASON=disabled$' || fail "disabled: $out"

# 019 wins when alerts exist and 019 stamp is oldest
printf '%s | fixture\n' "2025-01-01T00:00:00Z" >"$TMP/agents2/019-code-scanning-fixer/time-of-last-review.txt"
out=$(
  POS_REPO_ROOT="$TMP" IDLE_IMPROVE_SKIP_GH=1 IDLE_FAKE_019_OPEN=1 \
    bash "$TMP/scripts/idle-improvement-preflight.sh" "$TMP/digest.txt" >/dev/null
  grep -E '^G673_' "$TMP/digest.txt"
)
echo "$out" | grep -q '^G673_PICK=019$' || fail "019 with alerts: $out"

echo "OK: idle improvement preflight"
