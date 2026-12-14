#!/usr/bin/env bash
# Preflight for agent 019 (Code Scanning / CodeQL alert fixer).
# Picks ONE open alert per run (errors first, then warnings, oldest number).
# Does not fix code itself - emits G019_* for the loop / cursor agent.
#
# Usage: code-scanning-fixer-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   AGENT_019_ALLOW_WITH_OPEN=1  run even when an open code-scanning issue exists
#   AGENT_019_SEVERITY_MIN=warning|error|note  (default: warning - process errors then warnings)
#
# Emits:
#   G019_OK, G019_OPEN_COUNT, G019_DUE, G019_SKIP_OPEN
#   G019_ALERT_NUMBER, G019_ALERT_RULE, G019_ALERT_SEVERITY, G019_ALERT_PATH
#   G019_ALERT_URL, G019_ALERT_MESSAGE

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/019-code-scanning-fixer"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
ALLOW_OPEN="${AGENT_019_ALLOW_WITH_OPEN:-0}"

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

if ! command -v gh >/dev/null 2>&1; then
  emit "pos-agent-loop 019 code-scanning fixer preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
  emit "WARN: gh not on PATH"
  emit "G019_OK=0"
  emit "G019_OPEN_COUNT=0"
  emit "G019_DUE=0"
  emit "G019_SKIP_OPEN=0"
  exit 0
fi

OPEN_ISSUES=0
if OPEN_JSON=$(gh issue list --repo "$GH_REPO" --label code-scanning --state open --limit 20 --json number 2>/dev/null); then
  OPEN_ISSUES=$(OPEN_JSON="$OPEN_JSON" python3 -c 'import json,os; print(len(json.loads(os.environ.get("OPEN_JSON") or "[]")))')
else
  OPEN_ISSUES=0
fi

SKIP_OPEN=0
if [[ "$ALLOW_OPEN" != "1" ]] && (( OPEN_ISSUES > 0 )); then
  SKIP_OPEN=1
fi

# Also skip when a root task already tracks code-scanning work.
TASK_BLOCK=0
if compgen -G "${ROOT}/agents2/tasks/{FEAT,WIP,UNTESTED,TESTING}-*.md" >/dev/null 2>&1; then
  if grep -lE 'code-scanning:|Code Scanning alert' "${ROOT}/agents2/tasks/"*.md >/dev/null 2>&1; then
    TASK_BLOCK=1
    SKIP_OPEN=1
  fi
fi

ALERTS_JSON=$(
  gh api "repos/${GH_REPO}/code-scanning/alerts?state=open&per_page=100" 2>/dev/null || echo '[]'
)

PICK=$(
  ALERTS_JSON="$ALERTS_JSON" python3 - <<'PY'
import json, os

sev_rank = {"error": 0, "critical": 0, "high": 0, "warning": 1, "medium": 1, "note": 2, "low": 2}

try:
    alerts = json.loads(os.environ.get("ALERTS_JSON") or "[]")
except Exception:
    alerts = []

rows = []
for a in alerts:
    if (a.get("state") or "").lower() != "open":
        continue
    rule = a.get("rule") or {}
    sev = (rule.get("security_severity") or rule.get("severity") or "warning").lower()
    inst = a.get("most_recent_instance") or {}
    loc = inst.get("location") or {}
    msg = (inst.get("message") or {})
    if isinstance(msg, dict):
        text = msg.get("text") or ""
    else:
        text = str(msg or "")
    rows.append(
        {
            "number": a.get("number"),
            "rule": rule.get("id") or rule.get("name") or "unknown",
            "severity": sev,
            "rank": sev_rank.get(sev, 9),
            "path": loc.get("path") or "",
            "start_line": loc.get("start_line") or "",
            "html_url": a.get("html_url") or "",
            "message": (text or "")[:240].replace("\n", " "),
        }
    )

rows.sort(key=lambda r: (r["rank"], r["number"] or 0))
print("OPEN=%d" % len(rows))
if not rows:
    print("PICK=")
    print("---ALERTS---")
    print("(none)")
else:
    p = rows[0]
    print(
        "PICK=%s|%s|%s|%s|%s|%s|%s"
        % (
            p["number"],
            p["rule"],
            p["severity"],
            p["path"],
            p["start_line"],
            p["html_url"],
            p["message"].replace("|", "/"),
        )
    )
    print("---ALERTS---")
    for r in rows[:25]:
        print(
            f"#{r['number']} sev={r['severity']} rule={r['rule']} path={r['path']}:{r['start_line']}"
        )
PY
)

OPEN_COUNT=$(echo "$PICK" | sed -n 's/^OPEN=//p' | head -1)
PICK_LINE=$(echo "$PICK" | sed -n 's/^PICK=//p' | head -1)
ALERT_BLOCK=$(echo "$PICK" | sed -n '/^---ALERTS---$/,$p' | tail -n +2)

ALERT_NUMBER=""
ALERT_RULE=""
ALERT_SEVERITY=""
ALERT_PATH=""
ALERT_LINE=""
ALERT_URL=""
ALERT_MESSAGE=""
if [[ -n "$PICK_LINE" ]]; then
  IFS='|' read -r ALERT_NUMBER ALERT_RULE ALERT_SEVERITY ALERT_PATH ALERT_LINE ALERT_URL ALERT_MESSAGE <<< "$PICK_LINE"
fi

DUE=0
if [[ "$SKIP_OPEN" != "1" ]] && (( OPEN_COUNT > 0 )) && [[ -n "$ALERT_NUMBER" ]]; then
  DUE=1
fi

emit "pos-agent-loop 019 code-scanning fixer preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "open_code_scanning_alerts: ${OPEN_COUNT}"
emit "open_code-scanning_issues: ${OPEN_ISSUES}"
emit "task_block: ${TASK_BLOCK}"
emit "skip_open: ${SKIP_OPEN}"
emit "due: ${DUE}"
emit "picked_alert: ${ALERT_NUMBER:-none}"
emit "picked_rule: ${ALERT_RULE:-}"
emit "picked_severity: ${ALERT_SEVERITY:-}"
emit "picked_path: ${ALERT_PATH:-}:${ALERT_LINE:-}"
emit "picked_url: ${ALERT_URL:-}"
emit "picked_message: ${ALERT_MESSAGE:-}"
emit "=== open alerts (top 25) ==="
while IFS= read -r line; do
  [[ -z "$line" ]] && continue
  emit "$line"
done <<< "$ALERT_BLOCK"

emit "G019_OK=1"
emit "G019_OPEN_COUNT=${OPEN_COUNT}"
emit "G019_OPEN_ISSUES=${OPEN_ISSUES}"
emit "G019_SKIP_OPEN=${SKIP_OPEN}"
emit "G019_DUE=${DUE}"
emit "G019_ALERT_NUMBER=${ALERT_NUMBER}"
emit "G019_ALERT_RULE=${ALERT_RULE}"
emit "G019_ALERT_SEVERITY=${ALERT_SEVERITY}"
emit "G019_ALERT_PATH=${ALERT_PATH}"
emit "G019_ALERT_LINE=${ALERT_LINE}"
emit "G019_ALERT_URL=${ALERT_URL}"
emit "G019_ALERT_MESSAGE=${ALERT_MESSAGE}"

echo "{
  \"ok\": true,
  \"open_count\": ${OPEN_COUNT},
  \"open_issues\": ${OPEN_ISSUES},
  \"skip_open\": ${SKIP_OPEN},
  \"due\": ${DUE},
  \"alert_number\": \"${ALERT_NUMBER}\",
  \"alert_rule\": \"${ALERT_RULE}\",
  \"alert_severity\": \"${ALERT_SEVERITY}\",
  \"alert_path\": \"${ALERT_PATH}\"
}" >"${STATE_DIR}/last-scan.json"
