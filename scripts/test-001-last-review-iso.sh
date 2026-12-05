#!/usr/bin/env bash
# Regression: 001 log lookback must use the *latest* stamp ISO, not the first line.
# Refs #491 (stale ASGI escalate from Oct stamp + Dec combine-open-orders log).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMPDIR_T="${TMPDIR:-/tmp}/pos-test-001-stamp-$$"
mkdir -p "$TMPDIR_T/agents2/001-gh-reviewer"
trap 'rm -rf "$TMPDIR_T"' EXIT

STAMP="$TMPDIR_T/agents2/001-gh-reviewer/time-of-last-review.txt"
{
  echo "2026-10-03T19:45:15Z UTC | 001 local (no cursor-agent) | FEAT: 0 | NEW: 0"
  echo ""
  for i in $(seq 1 40); do
    printf '2026-11-01T12:%02d:00Z UTC | 001 local (no cursor-agent) | FEAT: 0 | NEW: 0\n\n' "$((i % 60))"
  done
  echo "2026-12-03T17:06:30Z UTC | 001 cursor-agent | FEAT: 2 | NEW: 0"
  echo ""
} >"$STAMP"

# Mirror last_review_iso_utc from agents2/pos-cursor-loop.sh (latest ISO, not head -1).
iso=$(grep -oE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$STAMP" | tail -1 || true)
if [[ "$iso" != "2026-12-03T17:06:30Z" ]]; then
  echo "FAIL: expected latest stamp 2026-12-03T17:06:30Z, got '${iso:-empty}'" >&2
  exit 1
fi

first=$(head -1 "$STAMP" | grep -oE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' | head -1 || true)
if [[ "$first" == "$iso" ]]; then
  echo "FAIL: test fixture needs distinct first vs last ISO" >&2
  exit 1
fi

export POS_REPO_ROOT="$TMPDIR_T"
export AGENT_001_STAMP_KEEP_LINES=30
"$ROOT/scripts/rotate-001-time-of-last-review.sh"

rotated="$STAMP"
archive="$TMPDIR_T/agents2/001-gh-reviewer/time-of-last-review.archive.txt"
[[ -f "$archive" ]] || { echo "FAIL: archive missing"; exit 1; }
lines=$(wc -l <"$rotated" | tr -d ' ')
if (( lines > 40 )); then
  echo "FAIL: rotated stamp still too long (lines=$lines)" >&2
  exit 1
fi
tail_iso=$(grep -oE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$rotated" | tail -1 || true)
if [[ "$tail_iso" != "2026-12-03T17:06:30Z" ]]; then
  echo "FAIL: rotate dropped latest stamp (got '${tail_iso:-empty}')" >&2
  exit 1
fi
if grep -q '2026-10-03T19:45:15Z' "$rotated"; then
  echo "FAIL: oldest stamp still in active file after rotate" >&2
  exit 1
fi
if ! grep -q '2026-10-03T19:45:15Z' "$archive"; then
  echo "FAIL: oldest stamp not archived" >&2
  exit 1
fi

echo "PASS: 001 last-review ISO uses latest stamp; rotate archives older lines"
