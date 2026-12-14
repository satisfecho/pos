#!/usr/bin/env bash
# Preflight for agent 019 (Code Scanning / CodeQL alert fixer).
# Picks ONE open alert still actionable on development (errors first).
# Skips alerts that are already fixed on refs/heads/development but still
# open on master (promote-pending) so the queue does not stall.
#
# Usage: code-scanning-fixer-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   AGENT_019_ALLOW_WITH_OPEN=1  run even when an open code-scanning *work* issue exists
#
# Emits G019_* for pos-cursor-loop.sh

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

# Only block on *active work* issues (agent:wip), not promote-pending trackers.
OPEN_WORK_ISSUES=0
OPEN_PROMOTE_ISSUES=0
if ISSUES_JSON=$(gh issue list --repo "$GH_REPO" --label code-scanning --state open --limit 30 --json number,title,labels,body 2>/dev/null); then
  EVAL_ISSUES=$(
    ISSUES_JSON="$ISSUES_JSON" python3 - <<'PY'
import json, os
issues = json.loads(os.environ.get("ISSUES_JSON") or "[]")
work = 0
promote = 0
for i in issues:
    labels = {((l.get("name") or "").lower()) for l in (i.get("labels") or [])}
    body = (i.get("body") or "") + "\n" + (i.get("title") or "")
    if "agent:wip" in labels or "agent:testing" in labels:
        work += 1
        continue
    if "promote" in body.lower() and "code-scanning:" in body.lower():
        promote += 1
        continue
    # Default: treat generic open code-scanning issues as soft block (work)
    work += 1
print(f"WORK={work}")
print(f"PROMOTE={promote}")
PY
  )
  OPEN_WORK_ISSUES=$(echo "$EVAL_ISSUES" | sed -n 's/^WORK=//p' | head -1)
  OPEN_PROMOTE_ISSUES=$(echo "$EVAL_ISSUES" | sed -n 's/^PROMOTE=//p' | head -1)
fi

SKIP_OPEN=0
TASK_BLOCK=0
if [[ "$ALLOW_OPEN" != "1" ]] && (( OPEN_WORK_ISSUES > 0 )); then
  SKIP_OPEN=1
fi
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
  ALERTS_JSON="$ALERTS_JSON" GH_REPO="$GH_REPO" python3 - <<'PY'
import json, os, subprocess

sev_rank = {"error": 0, "critical": 0, "high": 0, "warning": 1, "medium": 1, "note": 2, "low": 2}
repo = os.environ.get("GH_REPO") or "satisfecho/pos"

try:
    alerts = json.loads(os.environ.get("ALERTS_JSON") or "[]")
except Exception:
    alerts = []

def development_state(num: int):
    """Return open|fixed|unknown for refs/heads/development instance."""
    try:
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                f"repos/{repo}/code-scanning/alerts/{num}/instances?per_page=20",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        instances = json.loads(raw or "[]")
    except Exception:
        return "unknown"
    for inst in instances:
        ref = (inst.get("ref") or "").lower()
        if ref.endswith("/development") or ref == "refs/heads/development":
            return (inst.get("state") or "unknown").lower()
    return "unknown"

rows = []
promote_pending = []
for a in alerts:
    if (a.get("state") or "").lower() != "open":
        continue
    rule = a.get("rule") or {}
    sev = (rule.get("security_severity") or rule.get("severity") or "warning").lower()
    inst = a.get("most_recent_instance") or {}
    loc = inst.get("location") or {}
    msg = inst.get("message") or {}
    text = msg.get("text") if isinstance(msg, dict) else str(msg or "")
    num = a.get("number")
    rows.append(
        {
            "number": num,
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

# Probe development instance until first actionable (keep loop fast).
actionable = []
pick = None
for r in rows:
    st = development_state(int(r["number"]))
    r["dev_state"] = st
    if st == "fixed":
        promote_pending.append(r)
        continue
    actionable.append(r)
    pick = r
    break

print("OPEN=%d" % len(rows))
print("ACTIONABLE=%d" % (1 if pick else 0))
print("PROMOTE_PENDING=%d" % len(promote_pending))
if not pick:
    print("PICK=")
else:
    p = pick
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
if not rows:
    print("(none)")
else:
    probed_ids = {id(x) for x in promote_pending}
    if pick:
        probed_ids.add(id(pick))
    for r in rows[:30]:
        if id(r) in probed_ids:
            mark = "PROMOTE_PENDING" if r in promote_pending else "ACTIONABLE"
            dev = r.get("dev_state", "?")
        else:
            mark = "UNCHECKED"
            dev = "?"
        print(
            f"#{r['number']} sev={r['severity']} {mark} rule={r['rule']} "
            f"path={r['path']}:{r['start_line']} dev={dev}"
        )
PY
)

OPEN_COUNT=$(echo "$PICK" | sed -n 's/^OPEN=//p' | head -1)
ACTIONABLE_COUNT=$(echo "$PICK" | sed -n 's/^ACTIONABLE=//p' | head -1)
PROMOTE_PENDING_COUNT=$(echo "$PICK" | sed -n 's/^PROMOTE_PENDING=//p' | head -1)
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
if [[ "$SKIP_OPEN" != "1" ]] && (( ACTIONABLE_COUNT > 0 )) && [[ -n "$ALERT_NUMBER" ]]; then
  DUE=1
fi

emit "pos-agent-loop 019 code-scanning fixer preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "open_code_scanning_alerts: ${OPEN_COUNT}"
emit "actionable_on_development: ${ACTIONABLE_COUNT:-0}"
emit "promote_pending_master_only: ${PROMOTE_PENDING_COUNT:-0}"
emit "open_code-scanning_work_issues: ${OPEN_WORK_ISSUES}"
emit "open_code-scanning_promote_issues: ${OPEN_PROMOTE_ISSUES}"
emit "task_block: ${TASK_BLOCK}"
emit "skip_open: ${SKIP_OPEN}"
emit "due: ${DUE}"
emit "picked_alert: ${ALERT_NUMBER:-none}"
emit "picked_rule: ${ALERT_RULE:-}"
emit "picked_severity: ${ALERT_SEVERITY:-}"
emit "picked_path: ${ALERT_PATH:-}:${ALERT_LINE:-}"
emit "picked_url: ${ALERT_URL:-}"
emit "picked_message: ${ALERT_MESSAGE:-}"
emit "=== open alerts (top 30) ==="
while IFS= read -r line; do
  [[ -z "$line" ]] && continue
  emit "$line"
done <<< "$ALERT_BLOCK"

emit "G019_OK=1"
emit "G019_OPEN_COUNT=${OPEN_COUNT}"
emit "G019_ACTIONABLE_COUNT=${ACTIONABLE_COUNT:-0}"
emit "G019_PROMOTE_PENDING_COUNT=${PROMOTE_PENDING_COUNT:-0}"
emit "G019_OPEN_ISSUES=${OPEN_WORK_ISSUES}"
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
  \"open_count\": ${OPEN_COUNT:-0},
  \"actionable_count\": ${ACTIONABLE_COUNT:-0},
  \"promote_pending_count\": ${PROMOTE_PENDING_COUNT:-0},
  \"open_work_issues\": ${OPEN_WORK_ISSUES},
  \"skip_open\": ${SKIP_OPEN},
  \"due\": ${DUE},
  \"alert_number\": \"${ALERT_NUMBER}\",
  \"alert_rule\": \"${ALERT_RULE}\",
  \"alert_severity\": \"${ALERT_SEVERITY}\",
  \"alert_path\": \"${ALERT_PATH}\"
}" >"${STATE_DIR}/last-scan.json"
