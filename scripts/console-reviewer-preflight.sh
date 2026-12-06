#!/usr/bin/env bash
# Preflight for agent 014 (weekly browser console reviewer).
# Emits G014_* lines for pos-cursor-loop.sh.
#
# Usage: console-reviewer-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   CONSOLE_REVIEWER_PREFLIGHT_READONLY=1  (skip stamp writes; still write digest)
#   AGENT_014_ALLOW_WITH_OPEN=1  allow run even when open console-error issues exist
#
# Hard gate: if any open GitHub issues have label console-error, set
# G014_OPEN_CONSOLE_ISSUES>0 and G014_SKIP_OPEN=1 (loop must not invoke the agent).

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/014-console-reviewer"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
READONLY="${CONSOLE_REVIEWER_PREFLIGHT_READONLY:-1}"

mkdir -p "$STATE_DIR"
if [[ -n "$CTX" ]]; then
  mkdir -p "$(dirname "$CTX")"
  : >"$CTX"
fi

emit() {
  if [[ -n "$CTX" ]]; then
    echo "$*" >>"$CTX"
  else
    echo "$*"
  fi
}

LAST_ISO=""
if [[ -f "$STAMP_FILE" ]]; then
  LAST_ISO=$(grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$STAMP_FILE" 2>/dev/null | tail -1 || true)
fi

DAYS=999
WEEKLY_DUE=1
if [[ -n "$LAST_ISO" ]]; then
  DAYS=$(
    LAST_ISO="$LAST_ISO" python3 - <<'PY'
from datetime import datetime, timezone
import os
last = os.environ["LAST_ISO"][:19]
try:
    since = datetime.strptime(last, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    print(max(0, (now.date() - since.date()).days))
except Exception:
    print(999)
PY
  )
  if (( DAYS < 7 )); then
    WEEKLY_DUE=0
  fi
fi

OPEN_COUNT=0
OPEN_LIST=""
if command -v gh >/dev/null 2>&1; then
  OPEN_JSON=$(gh issue list --repo "$GH_REPO" --label console-error --state open --limit 40 --json number,title 2>/dev/null || echo '[]')
  OPEN_COUNT=$(OPEN_JSON="$OPEN_JSON" python3 -c 'import json,os; print(len(json.loads(os.environ.get("OPEN_JSON") or "[]")))')
  OPEN_LIST=$(OPEN_JSON="$OPEN_JSON" python3 -c '
import json, os
for i in json.loads(os.environ.get("OPEN_JSON") or "[]"):
    print("#%s: %s" % (i["number"], (i.get("title") or "")[:80]))
')
else
  emit "WARN: gh not on PATH — cannot check open console-error issues"
fi

SKIP_OPEN=0
if (( OPEN_COUNT > 0 )) && [[ "${AGENT_014_ALLOW_WITH_OPEN:-0}" != "1" ]]; then
  SKIP_OPEN=1
fi

emit "pos-agent-loop 014 console reviewer preflight — $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "days_since_last_review: ${DAYS}"
emit "weekly_due: ${WEEKLY_DUE}"
emit "open_console_error_issues: ${OPEN_COUNT}"
if [[ -n "$OPEN_LIST" ]]; then
  emit "=== open console-error issues ==="
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    emit "$line"
  done <<< "$OPEN_LIST"
fi
emit "=== Preflight summary ==="
emit "G014_OK=1"
emit "G014_DAYS_SINCE_LAST_REVIEW=${DAYS}"
emit "G014_WEEKLY_DUE=${WEEKLY_DUE}"
emit "G014_OPEN_CONSOLE_ISSUES=${OPEN_COUNT}"
emit "G014_SKIP_OPEN=${SKIP_OPEN}"

# Readonly path never stamps. Agent stamps after a real run.
if [[ "$READONLY" != "1" ]]; then
  :
fi

exit 0
