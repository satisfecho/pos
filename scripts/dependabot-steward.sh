#!/usr/bin/env bash
# Local Dependabot steward (agent 017 helper).
# Posts @dependabot rebase on conflicted Dependabot PRs (cooldown).
# Does not create GitHub issues. Does not merge. Does not touch human PRs.
#
# Usage: dependabot-steward.sh [digest_file]
# Env: POS_REPO_ROOT, AGENT_GH_REPO, AGENT_017_DRY_RUN=1

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/017-dependabot-steward"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
ACTIONS_FILE="${STATE_DIR}/last-actions.json"
PREFLIGHT="${ROOT}/scripts/dependabot-steward-preflight.sh"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
DRY="${AGENT_017_DRY_RUN:-0}"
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

NOW_ISO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
COMMENTED=0
SKIPPED=0

if [[ "${NEEDS_REBASE}" != "1" || -z "${REBASE_LIST}" ]]; then
  echo "017 steward: no Dependabot rebase comments needed (open=${OPEN_COUNT})"
  echo "${NOW_ISO} | LOCAL | open=${OPEN_COUNT} rebase=0 cursor_hint=$(grep -E '^G017_NEEDS_CURSOR=' "$CTX" | cut -d= -f2- || echo 0) | note=idle" >>"$STAMP_FILE"
  exit 0
fi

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
    ACTIONS_FILE="$ACTIONS_FILE" NUM="$num" NOW_ISO="$NOW_ISO" python3 - <<'PY'
import json, os
path = os.environ["ACTIONS_FILE"]
num = os.environ["NUM"]
now = os.environ["NOW_ISO"]
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    data = {}
entry = data.get(str(num)) or {}
entry["last_rebase_comment_at"] = now
entry["last_action"] = "rebase_comment"
data[str(num)] = entry
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, sort_keys=True)
    f.write("\n")
PY
  else
    echo "017 steward: WARN failed to comment on #$num" >&2
  fi
done

echo "${NOW_ISO} | LOCAL | open=${OPEN_COUNT} rebase=${COMMENTED} dry_skip=${SKIPPED} | note=posted_dependabot_rebase" >>"$STAMP_FILE"
echo "017 steward: done (rebase_comments=${COMMENTED})"
