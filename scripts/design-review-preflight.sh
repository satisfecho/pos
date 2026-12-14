#!/usr/bin/env bash
# Preflight for agent 018 (daily rotating design review).
# Picks one surface per day from config/design-review-surfaces.json.
# Emits G018_* for pos-cursor-loop.sh.
#
# Usage: design-review-preflight.sh [digest_file]
# Env: POS_REPO_ROOT, AGENT_GH_REPO, AGENT_018_ALLOW_WITH_OPEN=1

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/018-design-reviewer"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
CONFIG="${ROOT}/config/design-review-surfaces.json"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"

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

HOURS_SINCE=999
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
fi

INTERVAL_H=24
SURFACE_JSON=$(
  CONFIG="$CONFIG" python3 - <<'PY'
import json, os, datetime as dt
from pathlib import Path
cfg_path = Path(os.environ["CONFIG"])
cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {"surfaces": []}
surfaces = cfg.get("surfaces") or []
interval = int(cfg.get("interval_hours") or 24)
n = len(surfaces) or 1
doy = dt.datetime.now(dt.timezone.utc).timetuple().tm_yday
idx = (doy - 1) % n
surf = surfaces[idx] if surfaces else {"id": "landing", "path": "/", "auth": "none", "title": "Landing"}
print(json.dumps({"interval_hours": interval, "index": idx, "count": len(surfaces), "surface": surf}))
PY
)

INTERVAL_H=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["interval_hours"])')
SURFACE_ID=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["surface"].get("id",""))')
SURFACE_PATH=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["surface"].get("path",""))')
SURFACE_AUTH=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["surface"].get("auth","none"))')
SURFACE_TITLE=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["surface"].get("title",""))')
SURFACE_VIEWPORT=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["surface"].get("viewport","mobile"))')
SURFACE_INDEX=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["index"])')
SURFACE_COUNT=$(SURFACE_JSON="$SURFACE_JSON" python3 -c 'import json,os; print(json.loads(os.environ["SURFACE_JSON"])["count"])')

DAILY_DUE=0
if (( HOURS_SINCE >= INTERVAL_H )); then
  DAILY_DUE=1
fi

OPEN_COUNT=0
OPEN_LIST=""
if command -v gh >/dev/null 2>&1; then
  OPEN_JSON=$(gh issue list --repo "$GH_REPO" --label design-review --state open --limit 40 --json number,title 2>/dev/null || echo '[]')
  OPEN_COUNT=$(OPEN_JSON="$OPEN_JSON" python3 -c 'import json,os; print(len(json.loads(os.environ.get("OPEN_JSON") or "[]")))')
  OPEN_LIST=$(OPEN_JSON="$OPEN_JSON" python3 -c '
import json, os
for i in json.loads(os.environ.get("OPEN_JSON") or "[]"):
    print("#%s: %s" % (i["number"], (i.get("title") or "")[:80]))
')
else
  emit "WARN: gh not on PATH"
fi

SKIP_OPEN=0
if (( OPEN_COUNT > 0 )) && [[ "${AGENT_018_ALLOW_WITH_OPEN:-0}" != "1" ]]; then
  SKIP_OPEN=1
fi

emit "pos-agent-loop 018 design review preflight - $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "stamp: ${LAST_ISO:-never}"
emit "hours_since_last_review: ${HOURS_SINCE}"
emit "interval_hours: ${INTERVAL_H}"
emit "daily_due: ${DAILY_DUE}"
emit "surface_index: ${SURFACE_INDEX}/${SURFACE_COUNT}"
emit "surface_id: ${SURFACE_ID}"
emit "surface_title: ${SURFACE_TITLE}"
emit "surface_path: ${SURFACE_PATH}"
emit "surface_auth: ${SURFACE_AUTH}"
emit "surface_viewport: ${SURFACE_VIEWPORT}"
emit "open_design_review_issues: ${OPEN_COUNT}"
if [[ -n "$OPEN_LIST" ]]; then
  emit "=== open design-review issues ==="
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    emit "$line"
  done <<< "$OPEN_LIST"
fi
emit "=== rotation note ==="
emit "Day-of-year rotates through config/design-review-surfaces.json so each day reviews a different surface."
emit "G018_OK=1"
emit "G018_DAILY_DUE=${DAILY_DUE}"
emit "G018_OPEN_DESIGN_ISSUES=${OPEN_COUNT}"
emit "G018_SKIP_OPEN=${SKIP_OPEN}"
emit "G018_SURFACE_ID=${SURFACE_ID}"
emit "G018_SURFACE_PATH=${SURFACE_PATH}"
emit "G018_SURFACE_AUTH=${SURFACE_AUTH}"
emit "G018_SURFACE_VIEWPORT=${SURFACE_VIEWPORT}"

echo "{
  \"ok\": true,
  \"daily_due\": ${DAILY_DUE},
  \"skip_open\": ${SKIP_OPEN},
  \"surface_id\": \"${SURFACE_ID}\",
  \"surface_path\": \"${SURFACE_PATH}\",
  \"surface_auth\": \"${SURFACE_AUTH}\",
  \"surface_viewport\": \"${SURFACE_VIEWPORT}\"
}" >"${STATE_DIR}/last-scan.json"
