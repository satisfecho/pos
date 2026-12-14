#!/usr/bin/env bash
# Local Dependabot steward (agent 017 helper).
# 1) Posts @dependabot rebase on conflicted Dependabot PRs (cooldown).
# 2) Squash-merges at most ONE safe patch/minor Dependabot PR with green CI
#    (majors never auto-merged).
# Does not create GitHub issues. Does not touch human PRs.
#
# Usage: dependabot-steward.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO
#   AGENT_017_DRY_RUN=1
#   AGENT_017_AUTO_MERGE=0  disable the one-per-run merge (default: 1)

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/017-dependabot-steward"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
ACTIONS_FILE="${STATE_DIR}/last-actions.json"
PREFLIGHT="${ROOT}/scripts/dependabot-steward-preflight.sh"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
DRY="${AGENT_017_DRY_RUN:-0}"
AUTO_MERGE="${AGENT_017_AUTO_MERGE:-1}"
CTX="${1:-}"

mkdir -p "$STATE_DIR"
if [[ ! -f "$ACTIONS_FILE" ]]; then
  echo '{}' >"$ACTIONS_FILE"
fi

if [[ -z "$CTX" ]]; then
  CTX="${TMPDIR:-/tmp}/pos-agent-loop/017-latest-context.txt"
fi
mkdir -p "$(dirname "$CTX")"

POS_REPO_ROOT="$ROOT" AGENT_GH_REPO="$GH_REPO" bash "$PREFLIGHT" "$CTX"

REBASE_LIST=$(grep -E '^G017_REBASE_LIST=' "$CTX" 2>/dev/null | head -1 | cut -d= -f2- || true)
OPEN_COUNT=$(grep -E '^G017_OPEN_COUNT=' "$CTX" 2>/dev/null | head -1 | cut -d= -f2- || echo 0)
NEEDS_REBASE=$(grep -E '^G017_NEEDS_REBASE=' "$CTX" 2>/dev/null | head -1 | cut -d= -f2- || echo 0)
MERGE_CANDIDATE=$(grep -E '^G017_MERGE_CANDIDATE=' "$CTX" 2>/dev/null | head -1 | cut -d= -f2- || true)
NEEDS_MERGE=$(grep -E '^G017_NEEDS_MERGE=' "$CTX" 2>/dev/null | head -1 | cut -d= -f2- || echo 0)

NOW_ISO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
COMMENTED=0
SKIPPED=0
MERGED=0
MERGE_NOTE="none"

record_action() {
  local num="$1"
  local action="$2"
  ACTIONS_FILE="$ACTIONS_FILE" NUM="$num" NOW_ISO="$NOW_ISO" ACTION="$action" python3 - <<'PY'
import json, os
path = os.environ["ACTIONS_FILE"]
num = os.environ["NUM"]
now = os.environ["NOW_ISO"]
action = os.environ["ACTION"]
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    data = {}
entry = data.get(str(num)) or {}
entry["last_action"] = action
entry["last_action_at"] = now
if action == "rebase_comment":
    entry["last_rebase_comment_at"] = now
if action == "squash_merge":
    entry["last_merge_at"] = now
data[str(num)] = entry
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, sort_keys=True)
    f.write("\n")
PY
}

# --- rebase comments ---
if [[ "${NEEDS_REBASE}" == "1" && -n "${REBASE_LIST}" ]]; then
  IFS=',' read -r -a PRS <<< "$REBASE_LIST"
  for num in "${PRS[@]}"; do
    [[ -z "$num" ]] && continue
    if [[ "$DRY" == "1" ]]; then
      echo "017 steward DRY: would comment @dependabot rebase on #$num"
      SKIPPED=$((SKIPPED + 1))
      continue
    fi
    if gh pr comment "$num" --repo "$GH_REPO" --body "@dependabot rebase" >/dev/null; then
      echo "017 steward: commented @dependabot rebase on #$num"
      COMMENTED=$((COMMENTED + 1))
      record_action "$num" "rebase_comment"
    else
      echo "017 steward: WARN failed to comment on #$num" >&2
    fi
  done
else
  echo "017 steward: no Dependabot rebase comments needed (open=${OPEN_COUNT})"
fi

# --- one safe squash-merge per run ---
if [[ "$AUTO_MERGE" != "1" ]]; then
  MERGE_NOTE="auto_merge_disabled"
  echo "017 steward: auto-merge disabled (AGENT_017_AUTO_MERGE=0)"
elif [[ "${NEEDS_MERGE}" != "1" || -z "${MERGE_CANDIDATE}" ]]; then
  MERGE_NOTE="no_safe_candidate"
  echo "017 steward: no safe green Dependabot PR to merge this cycle"
else
  num="${MERGE_CANDIDATE}"
  if [[ "$DRY" == "1" ]]; then
    echo "017 steward DRY: would squash-merge #$num"
    MERGE_NOTE="dry_would_merge_${num}"
    SKIPPED=$((SKIPPED + 1))
  else
    # Re-check author + mergeable before merge (race with Dependabot).
    META=$(gh pr view "$num" --repo "$GH_REPO" --json number,title,author,mergeable,url 2>/dev/null || echo '{}')
    OK=$(
      META="$META" python3 - <<'PY'
import json, os
try:
    p = json.loads(os.environ.get("META") or "{}")
except Exception:
    p = {}
login = ((p.get("author") or {}).get("login") or "").lower()
mergeable = (p.get("mergeable") or "").upper()
is_dep = "dependabot" in login
print("1" if is_dep and mergeable == "MERGEABLE" else "0")
print((p.get("title") or "")[:100])
PY
    )
    IS_OK=$(echo "$OK" | head -1)
    TITLE=$(echo "$OK" | tail -n +2 | head -1)
    if [[ "$IS_OK" != "1" ]]; then
      echo "017 steward: skip merge #$num (not Dependabot MERGEABLE anymore)"
      MERGE_NOTE="stale_candidate_${num}"
    elif gh pr merge "$num" --repo "$GH_REPO" --squash --delete-branch; then
      echo "017 steward: squash-merged #$num (${TITLE})"
      MERGED=1
      MERGE_NOTE="merged_${num}"
      record_action "$num" "squash_merge"
    else
      echo "017 steward: WARN merge failed for #$num" >&2
      MERGE_NOTE="merge_failed_${num}"
    fi
  fi
fi

echo "${NOW_ISO} | LOCAL | open=${OPEN_COUNT} rebase=${COMMENTED} merged=${MERGED} dry_skip=${SKIPPED} | note=${MERGE_NOTE}" >>"$STAMP_FILE"
echo "017 steward: done (rebase_comments=${COMMENTED} merged=${MERGED} note=${MERGE_NOTE})"
