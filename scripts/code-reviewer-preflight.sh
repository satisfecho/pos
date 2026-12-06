#!/usr/bin/env bash
# Preflight for agent 015 (weekly senior code reviewer).
# Emits G015_* lines for pos-cursor-loop.sh and a short recent-commit digest.
#
# Usage: code-reviewer-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   CODE_REVIEWER_PREFLIGHT_READONLY=1
#   AGENT_015_ALLOW_WITH_OPEN=1  allow run even when open code-review issues exist
#   AGENT_015_LOOKBACK_DAYS      commits to list (default 7)
#
# Hard gate: open GitHub issues with label code-review → G015_SKIP_OPEN=1

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/015-code-reviewer"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
READONLY="${CODE_REVIEWER_PREFLIGHT_READONLY:-1}"
LOOKBACK_DAYS="${AGENT_015_LOOKBACK_DAYS:-7}"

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
  OPEN_JSON=$(gh issue list --repo "$GH_REPO" --label code-review --state open --limit 40 --json number,title 2>/dev/null || echo '[]')
  OPEN_COUNT=$(OPEN_JSON="$OPEN_JSON" python3 -c 'import json,os; print(len(json.loads(os.environ.get("OPEN_JSON") or "[]")))')
  OPEN_LIST=$(OPEN_JSON="$OPEN_JSON" python3 -c '
import json, os
for i in json.loads(os.environ.get("OPEN_JSON") or "[]"):
    print("#%s: %s" % (i["number"], (i.get("title") or "")[:80]))
')
else
  emit "WARN: gh not on PATH — cannot check open code-review issues"
fi

SKIP_OPEN=0
if (( OPEN_COUNT > 0 )) && [[ "${AGENT_015_ALLOW_WITH_OPEN:-0}" != "1" ]]; then
  SKIP_OPEN=1
fi

emit "pos-agent-loop 015 code reviewer preflight — $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "days_since_last_review: ${DAYS}"
emit "weekly_due: ${WEEKLY_DUE}"
emit "lookback_days: ${LOOKBACK_DAYS}"
emit "open_code_review_issues: ${OPEN_COUNT}"
if [[ -n "$OPEN_LIST" ]]; then
  emit "=== open code-review issues ==="
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    emit "$line"
  done <<< "$OPEN_LIST"
fi

emit "=== recent development commits (subjects) ==="
(
  cd "$ROOT"
  git log "origin/development" --since="${LOOKBACK_DAYS} days ago" --pretty=format:'%h %s' -n 40 2>/dev/null \
    || git log development --since="${LOOKBACK_DAYS} days ago" --pretty=format:'%h %s' -n 40 2>/dev/null \
    || true
) | while IFS= read -r line; do
  [[ -z "$line" ]] && continue
  emit "$line"
done

emit "=== recent paths (uniq, capped) ==="
(
  cd "$ROOT"
  git log "origin/development" --since="${LOOKBACK_DAYS} days ago" --name-only --pretty=format: -n 80 2>/dev/null \
    || git log development --since="${LOOKBACK_DAYS} days ago" --name-only --pretty=format: -n 80 2>/dev/null \
    || true
) | awk 'NF && !seen[$0]++ { print; if (++n >= 60) exit }' | while IFS= read -r line; do
  emit "$line"
done

emit "=== Preflight summary ==="
emit "G015_OK=1"
emit "G015_DAYS_SINCE_LAST_REVIEW=${DAYS}"
emit "G015_WEEKLY_DUE=${WEEKLY_DUE}"
emit "G015_OPEN_CODE_REVIEW_ISSUES=${OPEN_COUNT}"
emit "G015_SKIP_OPEN=${SKIP_OPEN}"

if [[ "$READONLY" != "1" ]]; then
  :
fi

exit 0
