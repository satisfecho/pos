#!/usr/bin/env bash
# Hard gate for closer (030) / move-agent-task-to-done.sh (#623).
# Refuse to archive a CLOSED task that looks like a partial delivery unless the
# Closing summary (or task body) records: Created follow-up: #NN
#
# Usage (repo root):
#   ./scripts/check-agent-partial-close.sh agents2/tasks/CLOSED-<issue>-YYYYMMDD-HHMM-slug.md
#
# Exit 0 = OK to archive. Exit 1 = refuse (partial without follow-up link).
# Skip: REJECTED-*, AGENT_PARTIAL_CLOSE_SKIP=1, or non-CLOSED basenames.
#
# Failure pattern: #601 closed after plan + first slice with no follow-up issues.
# Recovery follow-up for that product work: #624.

set -euo pipefail

if [ "${1:-}" = "" ]; then
  echo "usage: $0 <path-to-CLOSED-*.md>" >&2
  exit 1
fi

if [ "${AGENT_PARTIAL_CLOSE_SKIP:-0}" = "1" ]; then
  echo "$0: AGENT_PARTIAL_CLOSE_SKIP=1 - skipping partial-close gate" >&2
  exit 0
fi

TASK_PATH="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
BASENAME="$(basename "$TASK_PATH")"

if [[ "$BASENAME" =~ ^REJECTED- ]]; then
  exit 0
fi

if [[ ! "$BASENAME" =~ ^CLOSED- ]]; then
  echo "$0: expected CLOSED-*.md, got: $BASENAME" >&2
  exit 1
fi

if [ ! -f "$TASK_PATH" ]; then
  echo "$0: file not found: $TASK_PATH" >&2
  exit 1
fi

# Prefer Closing summary block when present so Testing-instructions examples
# (Delivery: partial samples) do not false-fail a complete close.
extract_scan_text() {
  python3 - "$TASK_PATH" <<'PY'
import re, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
# Top closing summary between --- fences, or from "## Closing summary" to next ##/---
m = re.search(
    r"(?is)^---\s*\n##\s*Closing summary.*?\n---\s*(?:\n|$)",
    text,
)
if m:
    print(m.group(0))
    sys.exit(0)
m = re.search(
    r"(?is)^##\s*Closing summary[^\n]*\n(.*?)(?=^---\s*$|^##\s|\Z)",
    text,
    re.M,
)
if m:
    print(m.group(0))
    sys.exit(0)
# No summary yet: scan full file (pre-summary archive attempt / soft markers).
print(text)
PY
}

SCAN_TEXT="$(extract_scan_text)"

has_created_follow_up() {
  printf '%s' "$SCAN_TEXT" | grep -qiE 'Created follow-up:[[:space:]]*#[0-9]+'
}

has_delivery_complete() {
  printf '%s' "$SCAN_TEXT" | grep -qiE '(^|[[:space:]*-])\*?\*?Delivery:?\*?\*?[[:space:]]*complete\b'
}

has_delivery_partial() {
  printf '%s' "$SCAN_TEXT" | grep -qiE '(^|[[:space:]*-])\*?\*?Delivery:?\*?\*?[[:space:]]*partial\b'
}

# Soft markers for "more ordered work remains" (avoid bare "follow-up" alone).
looks_partial_soft() {
  printf '%s' "$SCAN_TEXT" | grep -qiE \
    'first slice|first step|left for later|left for follow-up|remaining (work|slices?|steps?)|deferred|further slices should|should be tracked separately'
}

if has_created_follow_up; then
  exit 0
fi

if has_delivery_complete && ! has_delivery_partial; then
  exit 0
fi

if has_delivery_partial || looks_partial_soft; then
  cat >&2 <<EOF
$0: refuse to archive partial delivery without a follow-up issue link.

Task: $BASENAME
Required in Closing summary (and parent GitHub comment): Created follow-up: #NN
See agents2/030-closing-reviewer.md and issue #623.
#601 pattern: closed after first slice with no follow-ups; product recovery is #624.

Create the next-slice GitHub issue(s), record Created follow-up: #NN, then retry.
Override (emergency only): AGENT_PARTIAL_CLOSE_SKIP=1
EOF
  exit 1
fi

exit 0
