#!/usr/bin/env bash
# Preflight for agent 017 (Dependabot PR steward).
# Lists open PRs authored by Dependabot. Does not create GitHub issues.
#
# Usage: dependabot-steward-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   DEPENDABOT_STEWARD_PREFLIGHT_READONLY=1
#   AGENT_017_REBASE_COOLDOWN_HOURS  min hours between @dependabot rebase on same PR (default 24)
#
# Emits G017_* for pos-cursor-loop.sh:
#   G017_OK=1 when gh worked
#   G017_OPEN_COUNT
#   G017_CONFLICT_COUNT
#   G017_NEEDS_REBASE=1 when at least one conflicted PR is due for @dependabot rebase
#   G017_NEEDS_CURSOR=1 when conflicted after recent rebase, or CI failure needs human/agent help
#   G017_NEEDS_MERGE=1 when at least one safe (non-major) PR is MERGEABLE with green CI
#   G017_MERGE_CANDIDATE=N  first safe PR number to squash-merge this cycle (empty if none)
#   G017_MERGE_CANDIDATE_LIST=comma list (ordered: patch then minor)
#   G017_DUE=1 when open Dependabot PRs exist and steward should run (local and/or cursor)

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/017-dependabot-steward"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
ACTIONS_FILE="${STATE_DIR}/last-actions.json"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
COOLDOWN_H="${AGENT_017_REBASE_COOLDOWN_HOURS:-24}"

mkdir -p "$STATE_DIR"
if [[ ! -f "$ACTIONS_FILE" ]]; then
  echo '{}' >"$ACTIONS_FILE"
fi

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
# Daily cursor wake must ignore LOCAL steward lines (they append every few minutes).
# Prefer last CURSOR stamp; fall back to oldest useful signal = never → due now.
LAST_CURSOR_ISO=""
if [[ -f "$STAMP_FILE" ]]; then
  LAST_ISO=$(grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$STAMP_FILE" 2>/dev/null | tail -1 || true)
  LAST_CURSOR_ISO=$(
    grep -E '\| CURSOR \|' "$STAMP_FILE" 2>/dev/null \
      | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' \
      | tail -1 || true
  )
fi

if ! command -v gh >/dev/null 2>&1; then
  emit "pos-agent-loop 017 dependabot steward preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
  emit "WARN: gh not on PATH"
  emit "G017_OK=0"
  emit "G017_OPEN_COUNT=0"
  emit "G017_CONFLICT_COUNT=0"
  emit "G017_NEEDS_REBASE=0"
  emit "G017_NEEDS_CURSOR=0"
  emit "G017_DUE=0"
  exit 0
fi

PRS_JSON=$(
  gh pr list --repo "$GH_REPO" --state open --limit 100 \
    --json number,title,author,mergeable,headRefName,url,updatedAt,statusCheckRollup \
    2>/dev/null || echo '[]'
)

EVAL=$(
  PRS_JSON="$PRS_JSON" ACTIONS_FILE="$ACTIONS_FILE" COOLDOWN_H="$COOLDOWN_H" python3 - <<'PY'
import json, os, re, datetime as dt

raw = os.environ.get("PRS_JSON") or "[]"
try:
    prs = json.loads(raw)
except Exception:
    prs = []

actions_path = os.environ["ACTIONS_FILE"]
try:
    with open(actions_path, encoding="utf-8") as f:
        actions = json.load(f)
except Exception:
    actions = {}

cooldown_h = float(os.environ.get("COOLDOWN_H") or "24")
now = dt.datetime.now(dt.timezone.utc)

def is_dependabot(pr):
    a = pr.get("author") or {}
    login = (a.get("login") or "").lower()
    return login in ("dependabot", "dependabot[bot]", "app/dependabot") or "dependabot" in login

def last_rebase_at(num):
    entry = actions.get(str(num)) or {}
    iso = entry.get("last_rebase_comment_at") or ""
    if not iso:
        return None
    try:
        return dt.datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None

def check_failed(pr):
    rollup = pr.get("statusCheckRollup") or []
    for c in rollup:
        state = (c.get("state") or c.get("conclusion") or "").upper()
        if state in ("FAILURE", "FAILED", "ERROR", "CANCELLED", "TIMED_OUT"):
            return True
    return False

def check_pending(pr):
    rollup = pr.get("statusCheckRollup") or []
    if not rollup:
        return True
    for c in rollup:
        state = (c.get("state") or c.get("conclusion") or "").upper()
        if state in ("PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING"):
            return True
        status = (c.get("status") or "").upper()
        if status in ("PENDING", "QUEUED", "IN_PROGRESS", "EXPECTED", "WAITING"):
            return True
    return False

def check_all_green(pr):
    if check_failed(pr) or check_pending(pr):
        return False
    rollup = pr.get("statusCheckRollup") or []
    if not rollup:
        return False
    okish = {"SUCCESS", "NEUTRAL", "SKIPPED", "COMPLETED", "PASSING"}
    for c in rollup:
        state = (c.get("conclusion") or c.get("state") or "").upper()
        if state and state not in okish:
            return False
    return True

def bump_kind(title):
    t = title or ""
    m = re.search(
        r"from\s+v?(\d+)(?:\.(\d+))?(?:\.(\d+))?.*?to\s+v?(\d+)(?:\.(\d+))?(?:\.(\d+))?",
        t,
        re.I,
    )
    if not m:
        return "unknown"
    a, b, c = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    d, e, f = int(m.group(4)), int(m.group(5) or 0), int(m.group(6) or 0)
    if d > a:
        return "major"
    if d == a and e > b:
        return "minor"
    if d == a and e == b and f >= c:
        return "patch"
    return "unknown"

def is_blocked_major(title, kind):
    """Block majors and all runtime/base-image / Actions major-line upgrades."""
    t = (title or "").lower()
    # Never auto-merge Docker/runtime image or Actions major-line bumps
    # (Python 3.12→3.13 parses as semver "minor" but is a planned upgrade).
    for needle in (
        "python from",
        "bump python from",
        "node from",
        "bump node from",
        "ag-grid",
        "@types/node",
        "actions/checkout",
        "actions/setup-node",
        "actions/setup-python",
        "github/codeql-action",
    ):
        if needle in t:
            return True
    if kind == "major":
        return True
    if kind != "unknown":
        return False
    m = re.search(r"from\s+v?(\d+).*?to\s+v?(\d+)", t, re.I)
    if not m or int(m.group(2)) <= int(m.group(1)):
        return False
    if "@angular/" in t:
        return True
    return False

deps = [p for p in prs if is_dependabot(p)]
conflicts = []
failed_ci = []
needs_rebase = []
needs_cursor = []
merge_candidates = []
lines = []

for p in deps:
    num = p.get("number")
    mergeable = (p.get("mergeable") or "UNKNOWN").upper()
    title = (p.get("title") or "")[:120]
    url = p.get("url") or ""
    head = p.get("headRefName") or ""
    failed = check_failed(p)
    pending = check_pending(p)
    green = check_all_green(p)
    kind = bump_kind(title)
    blocked = is_blocked_major(title, kind)
    lines.append(
        f"#{num} mergeable={mergeable} failed={int(failed)} pending={int(pending)} "
        f"green={int(green)} kind={kind} blocked_major={int(blocked)} {title[:90]}"
    )
    lines.append(f"  head={head}")
    lines.append(f"  {url}")
    if mergeable == "CONFLICTING":
        conflicts.append(num)
        lr = last_rebase_at(num)
        if lr is None or (now - lr).total_seconds() >= cooldown_h * 3600:
            needs_rebase.append(num)
        else:
            needs_cursor.append(num)
    if failed:
        failed_ci.append(num)
    # patch / minor / unknown (e.g. pip floor bumps). Majors and runtime images blocked above.
    if mergeable == "MERGEABLE" and green and not blocked and kind in ("patch", "minor", "unknown"):
        rank = 0 if kind == "patch" else (1 if kind == "minor" else 2)
        merge_candidates.append((rank, num, kind, title[:80]))

merge_candidates.sort(key=lambda x: (x[0], x[1]))
merge_list = [str(x[1]) for x in merge_candidates]
merge_first = merge_list[0] if merge_list else ""

print("OPEN=%d" % len(deps))
print("CONFLICT=%d" % len(conflicts))
print("FAILED_CI=%d" % len(failed_ci))
print("NEEDS_REBASE=%d" % len(needs_rebase))
print("NEEDS_CURSOR=%d" % len(needs_cursor))
print("MERGE_CANDIDATES=%d" % len(merge_candidates))
print("REBASE_LIST=%s" % ",".join(str(n) for n in needs_rebase))
print("CURSOR_LIST=%s" % ",".join(str(n) for n in needs_cursor))
print("FAILED_CI_LIST=%s" % ",".join(str(n) for n in failed_ci))
print("MERGE_CANDIDATE=%s" % merge_first)
print("MERGE_CANDIDATE_LIST=%s" % ",".join(merge_list))
print("---PRS---")
print("\n".join(lines) if lines else "(none)")
PY
)

OPEN_COUNT=$(echo "$EVAL" | sed -n 's/^OPEN=//p' | head -1)
CONFLICT_COUNT=$(echo "$EVAL" | sed -n 's/^CONFLICT=//p' | head -1)
FAILED_CI_COUNT=$(echo "$EVAL" | sed -n 's/^FAILED_CI=//p' | head -1)
NEEDS_REBASE_N=$(echo "$EVAL" | sed -n 's/^NEEDS_REBASE=//p' | head -1)
NEEDS_CURSOR_N=$(echo "$EVAL" | sed -n 's/^NEEDS_CURSOR=//p' | head -1)
MERGE_CANDIDATES_N=$(echo "$EVAL" | sed -n 's/^MERGE_CANDIDATES=//p' | head -1)
REBASE_LIST=$(echo "$EVAL" | sed -n 's/^REBASE_LIST=//p' | head -1)
CURSOR_LIST=$(echo "$EVAL" | sed -n 's/^CURSOR_LIST=//p' | head -1)
FAILED_CI_LIST=$(echo "$EVAL" | sed -n 's/^FAILED_CI_LIST=//p' | head -1)
MERGE_CANDIDATE=$(echo "$EVAL" | sed -n 's/^MERGE_CANDIDATE=//p' | head -1)
MERGE_CANDIDATE_LIST=$(echo "$EVAL" | sed -n 's/^MERGE_CANDIDATE_LIST=//p' | head -1)
PR_BLOCK=$(echo "$EVAL" | sed -n '/^---PRS---$/,$p' | tail -n +2)

# Daily cursor review when CI is red on Dependabot PRs (not every 5-minute cycle).
CURSOR_DAILY_DUE=0
if [[ -n "$LAST_ISO" ]]; then
  HOURS_SINCE=$(
    LAST_ISO="$LAST_ISO" python3 - <<'PY'
from datetime import datetime, timezone
import os
last = os.environ["LAST_ISO"][:19]
try:
    since = datetime.strptime(last, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    print(int((now - since).total_seconds() // 3600))
except Exception:
    print(999)
PY
  )
else
  HOURS_SINCE=999
fi
# Wake cursor about daily when safe auto-merge is empty but PRs remain
# (majors, red CI, or both). Default on so the queue does not stall forever.
# Interval uses last CURSOR stamp only (LOCAL steward lines must not reset it).
DAILY_H="${AGENT_017_CURSOR_INTERVAL_HOURS:-24}"
CURSOR_ON_STUCK="${AGENT_017_CURSOR_ON_STUCK:-1}"
CURSOR_HOURS_SINCE=999
if [[ -n "$LAST_CURSOR_ISO" ]]; then
  CURSOR_HOURS_SINCE=$(
    LAST_ISO="$LAST_CURSOR_ISO" python3 - <<'PY'
from datetime import datetime, timezone
import os
last = os.environ["LAST_ISO"][:19]
try:
    since = datetime.strptime(last, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    print(int((now - since).total_seconds() // 3600))
except Exception:
    print(999)
PY
  )
fi
if [[ "$CURSOR_ON_STUCK" == "1" ]] && (( OPEN_COUNT > 0 )) && (( MERGE_CANDIDATES_N == 0 )) && (( CURSOR_HOURS_SINCE >= DAILY_H )); then
  CURSOR_DAILY_DUE=1
  if [[ -z "${CURSOR_LIST}" ]]; then
    if [[ -n "${FAILED_CI_LIST}" ]]; then
      CURSOR_LIST="${FAILED_CI_LIST}"
      NEEDS_CURSOR_N="${FAILED_CI_COUNT}"
    else
      # No safe candidate and no red-CI list: still wake for coordinated majors.
      CURSOR_LIST="stuck_majors"
      NEEDS_CURSOR_N=1
    fi
  fi
fi
# Legacy opt-in name (same daily wake for red CI only).
if [[ "${AGENT_017_CURSOR_ON_FAILED_CI:-0}" == "1" ]] && (( FAILED_CI_COUNT > 0 )) && (( CURSOR_HOURS_SINCE >= DAILY_H )); then
  CURSOR_DAILY_DUE=1
  if [[ -z "${CURSOR_LIST}" || "${CURSOR_LIST}" == "stuck_majors" ]]; then
    CURSOR_LIST="${FAILED_CI_LIST}"
    NEEDS_CURSOR_N="${FAILED_CI_COUNT}"
  fi
fi

NEEDS_REBASE=0
NEEDS_CURSOR=0
NEEDS_MERGE=0
DUE=0
(( NEEDS_REBASE_N > 0 )) && NEEDS_REBASE=1
if (( NEEDS_CURSOR_N > 0 )) || (( CURSOR_DAILY_DUE == 1 )); then
  NEEDS_CURSOR=1
fi
(( MERGE_CANDIDATES_N > 0 )) && NEEDS_MERGE=1
(( OPEN_COUNT > 0 )) && DUE=1

emit "pos-agent-loop 017 dependabot steward preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "cursor_stamp: ${LAST_CURSOR_ISO:-never}"
emit "cursor_hours_since: ${CURSOR_HOURS_SINCE:-999}"
emit "rebase_cooldown_hours: ${COOLDOWN_H}"
emit "open_dependabot_prs: ${OPEN_COUNT}"
emit "conflict_count: ${CONFLICT_COUNT}"
emit "failed_ci_count: ${FAILED_CI_COUNT}"
emit "merge_candidates: ${MERGE_CANDIDATES_N:-0}"
emit "merge_candidate: ${MERGE_CANDIDATE:-}"
emit "cursor_daily_due: ${CURSOR_DAILY_DUE}"
emit "needs_rebase: ${NEEDS_REBASE}"
emit "needs_cursor: ${NEEDS_CURSOR}"
emit "needs_merge: ${NEEDS_MERGE}"
emit "rebase_list: ${REBASE_LIST:-}"
emit "cursor_list: ${CURSOR_LIST:-}"
emit "failed_ci_list: ${FAILED_CI_LIST:-}"
emit "merge_candidate_list: ${MERGE_CANDIDATE_LIST:-}"
emit "=== open Dependabot PRs ==="
while IFS= read -r line; do
  [[ -z "$line" ]] && continue
  emit "$line"
done <<< "$PR_BLOCK"

emit "G017_OK=1"
emit "G017_OPEN_COUNT=${OPEN_COUNT}"
emit "G017_CONFLICT_COUNT=${CONFLICT_COUNT}"
emit "G017_FAILED_CI_COUNT=${FAILED_CI_COUNT}"
emit "G017_NEEDS_REBASE=${NEEDS_REBASE}"
emit "G017_NEEDS_CURSOR=${NEEDS_CURSOR}"
emit "G017_NEEDS_MERGE=${NEEDS_MERGE}"
emit "G017_CURSOR_DAILY_DUE=${CURSOR_DAILY_DUE}"
emit "G017_DUE=${DUE}"
emit "G017_REBASE_LIST=${REBASE_LIST}"
emit "G017_CURSOR_LIST=${CURSOR_LIST}"
emit "G017_FAILED_CI_LIST=${FAILED_CI_LIST}"
emit "G017_MERGE_CANDIDATE=${MERGE_CANDIDATE}"
emit "G017_MERGE_CANDIDATE_LIST=${MERGE_CANDIDATE_LIST}"

# Machine-readable copy for local steward
echo "{
  \"ok\": true,
  \"open_count\": ${OPEN_COUNT},
  \"conflict_count\": ${CONFLICT_COUNT},
  \"failed_ci_count\": ${FAILED_CI_COUNT},
  \"merge_candidates\": ${MERGE_CANDIDATES_N:-0},
  \"needs_rebase\": ${NEEDS_REBASE},
  \"needs_cursor\": ${NEEDS_CURSOR},
  \"needs_merge\": ${NEEDS_MERGE},
  \"cursor_daily_due\": ${CURSOR_DAILY_DUE},
  \"rebase_list\": \"${REBASE_LIST}\",
  \"cursor_list\": \"${CURSOR_LIST}\",
  \"failed_ci_list\": \"${FAILED_CI_LIST}\",
  \"merge_candidate\": \"${MERGE_CANDIDATE}\",
  \"merge_candidate_list\": \"${MERGE_CANDIDATE_LIST}\"
}" >"${STATE_DIR}/last-scan.json"
