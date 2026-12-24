#!/usr/bin/env bash
# Preflight for idle improvement (#673): when the live queue is empty and
# cadence reviewers are not due, pick ONE existing reviewer to wake early.
#
# Usage: idle-improvement-preflight.sh [digest_file]
# Env:
#   POS_REPO_ROOT, AGENT_GH_REPO (default satisfecho/pos)
#   AGENT_IDLE_IMPROVE=0                 disable
#   AGENT_IDLE_IMPROVE_INTERVAL_HOURS    min hours between idle sweeps (default 6)
#   AGENT_IDLE_REVIEWER_MIN_HOURS        min hours since that reviewer's stamp (default 24)
#   AGENT_IDLE_SKIP_RECENT_MINUTES       skip if a candidate stamped this recently (default 30)
#   IDLE_IMPROVE_SKIP_GH=1               tests: do not call gh; use IDLE_FAKE_* 
#   IDLE_FAKE_OPEN_014 / _015 / _016 / _018   1 = hard-skip that reviewer
#   IDLE_FAKE_019_OPEN                   1 = Code Scanning alerts exist
#   IDLE_FAKE_008_PAUSE                  1 = 008 new-backlog pause
#   IDLE_FAKE_DIRTY                      1 = non-stamp dirty tree
#   IDLE_IMPROVE_NOW_ISO                 unused (ages use wall clock)
#
# Emits G673_* summary lines. Exit 0 always.

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
TASKDIR="${ROOT}/agents2/tasks"
CTX="${1:-}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
# shellcheck source=lib/idle-improvement.sh
source "${ROOT}/scripts/lib/idle-improvement.sh"

G673_OK=1
G673_RUN=0
G673_IDLE=0
G673_PICK=""
G673_REASON="init"
G673_QUEUE_BUSY=0
G673_INTERVAL_WAIT=0

emit() {
  if [[ -n "$CTX" ]]; then
    echo "$*" >>"$CTX"
  else
    echo "$*"
  fi
}

if [[ -n "$CTX" ]]; then
  mkdir -p "$(dirname "$CTX")"
  : >"$CTX"
fi

INTERVAL_H="${AGENT_IDLE_IMPROVE_INTERVAL_HOURS:-6}"
MIN_H="${AGENT_IDLE_REVIEWER_MIN_HOURS:-24}"
RECENT_M="${AGENT_IDLE_SKIP_RECENT_MINUTES:-30}"
INTERVAL_S=$((INTERVAL_H * 3600))
MIN_S=$((MIN_H * 3600))
RECENT_S=$((RECENT_M * 60))

stamp_008="${ROOT}/agents2/008-enhancement-reviewer/time-of-last-review.txt"
stamp_014="${ROOT}/agents2/014-console-reviewer/time-of-last-review.txt"
stamp_015="${ROOT}/agents2/015-code-reviewer/time-of-last-review.txt"
stamp_016="${ROOT}/agents2/016-security-police/time-of-last-review.txt"
stamp_018="${ROOT}/agents2/018-design-reviewer/time-of-last-review.txt"
stamp_019="${ROOT}/agents2/019-code-scanning-fixer/time-of-last-review.txt"
stamp_idle="${ROOT}/agents2/021-idle-improvement/time-of-last-review.txt"

gh_open_label_count() {
  local label="$1"
  local json n
  if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" == "1" ]]; then
    echo 0
    return 0
  fi
  if ! command -v gh >/dev/null 2>&1; then
    echo -1
    return 0
  fi
  # --jq avoids gh ANSI color on a TTY breaking JSON parsers.
  n=$(NO_COLOR=1 GH_PAGER=cat gh issue list --repo "$GH_REPO" --label "$label" --state open --limit 40 --json number --jq 'length' 2>/dev/null || true)
  if [[ ! "$n" =~ ^[0-9]+$ ]]; then
    echo -1
    return 0
  fi
  echo "$n"
}

non_stamp_dirty() {
  if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" == "1" ]]; then
    echo "${IDLE_FAKE_DIRTY:-0}"
    return 0
  fi
  local f n=0
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    case "$f" in
      agents2/001-gh-reviewer/time-of-last-review.txt) continue ;;
      agents2/005-marketing-repos-reviewer/time-of-last-review.txt) continue ;;
      agents2/005-marketing-repos-reviewer/last-scan.json) continue ;;
      agents2/008-enhancement-reviewer/time-of-last-review.txt) continue ;;
      agents2/008-enhancement-reviewer/last-scan.json) continue ;;
      agents2/011-upstream-monitor/time-of-last-review.txt) continue ;;
      agents2/011-upstream-monitor/last-scan.json) continue ;;
      agents2/013-weekly-blog/time-of-last-review.txt) continue ;;
      agents2/013-weekly-blog/last-scan.json) continue ;;
      agents2/014-console-reviewer/time-of-last-review.txt) continue ;;
      agents2/014-console-reviewer/last-scan.json) continue ;;
      agents2/015-code-reviewer/time-of-last-review.txt) continue ;;
      agents2/015-code-reviewer/last-scan.json) continue ;;
      agents2/016-security-police/time-of-last-review.txt) continue ;;
      agents2/016-security-police/last-scan.json) continue ;;
      agents2/017-dependabot-steward/time-of-last-review.txt) continue ;;
      agents2/017-dependabot-steward/last-scan.json) continue ;;
      agents2/017-dependabot-steward/last-actions.json) continue ;;
      agents2/018-design-reviewer/time-of-last-review.txt) continue ;;
      agents2/018-design-reviewer/last-scan.json) continue ;;
      agents2/019-code-scanning-fixer/time-of-last-review.txt) continue ;;
      agents2/019-code-scanning-fixer/last-scan.json) continue ;;
      agents2/021-idle-improvement/time-of-last-review.txt) continue ;;
      agents2/021-idle-improvement/last-scan.json) continue ;;
    esac
    n=$((n + 1))
  done < <(
    cd "$ROOT" && {
      git diff --name-only HEAD 2>/dev/null || true
      git diff --name-only --cached 2>/dev/null || true
      git ls-files --others --exclude-standard 2>/dev/null || true
    } | sort -u
  )
  if (( n > 0 )); then
    echo 1
  else
    echo 0
  fi
}

code_scanning_open() {
  if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" == "1" ]]; then
    echo "${IDLE_FAKE_019_OPEN:-0}"
    return 0
  fi
  # Count only; do not run 019 preflight (that writes last-scan.json).
  if ! command -v gh >/dev/null 2>&1; then
    echo 0
    return 0
  fi
  local n
  n=$(NO_COLOR=1 GH_PAGER=cat gh api "repos/${GH_REPO}/code-scanning/alerts?state=open&per_page=1" --jq 'length' 2>/dev/null || echo 0)
  echo "${n:-0}"
}

enhancement_pause() {
  if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" == "1" ]]; then
    echo "${IDLE_FAKE_008_PAUSE:-0}"
    return 0
  fi
  # Idle already skips when any NEW-* exists. Pause only if somehow deep.
  local max="${ENHANCEMENT_NEW_BACKLOG_MAX:-20}"
  local n
  n=$(idle_count_root_glob "$TASKDIR" 'NEW-*.md')
  if (( n > max )); then
    echo 1
  else
    echo 0
  fi
}

emit "pos-agent-loop 021 idle improvement preflight — $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
emit "repo: ${GH_REPO}"
emit "interval_hours: ${INTERVAL_H}"
emit "reviewer_min_hours: ${MIN_H}"
emit "skip_recent_minutes: ${RECENT_M}"

if [[ "${AGENT_IDLE_IMPROVE:-1}" == "0" ]]; then
  G673_REASON="disabled"
  emit "skip: AGENT_IDLE_IMPROVE=0"
  emit "=== Preflight summary ==="
  emit "G673_OK=1"
  emit "G673_RUN=0"
  emit "G673_IDLE=0"
  emit "G673_PICK="
  emit "G673_REASON=${G673_REASON}"
  emit "G673_QUEUE_BUSY=0"
  emit "G673_INTERVAL_WAIT=0"
  exit 0
fi

busy_n=0
busy_n=$((busy_n + $(idle_count_root_glob "$TASKDIR" 'NEW-*.md' 'WIP-*.md' 'UNTESTED-*.md' 'TESTING-*.md' 'CLOSED-*.md')))
busy_n=$((busy_n + $(idle_count_actionable_feat "$TASKDIR")))
parked_feat=$(idle_count_root_glob "$TASKDIR" 'FEAT-*.md')
emit "root_busy_tasks: ${busy_n}"
emit "root_feat_files: ${parked_feat} (parked waiting-for-human FEAT does not block idle)"

if (( busy_n > 0 )); then
  G673_QUEUE_BUSY=1
  G673_REASON="queue_busy"
fi

dirty=$(non_stamp_dirty)
emit "non_stamp_dirty: ${dirty}"
if [[ "$dirty" == "1" ]] && [[ "$G673_REASON" == "init" ]]; then
  G673_QUEUE_BUSY=1
  G673_REASON="dirty_tree"
fi

# 001 leftover untracked issues: live product intake still pending.
if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" != "1" ]]; then
  ctx001="${AGENT_LOOP_TMP:-${TMPDIR:-/tmp}/pos-agent-loop}/001-latest-context.txt"
  if [[ -f "$ctx001" ]]; then
    untracked=$(grep -E '^G001_UNTRACKED_ISSUES=' "$ctx001" 2>/dev/null | tail -1 | cut -d= -f2 || echo 0)
    emit "g001_untracked_issues: ${untracked:-0}"
    if [[ "${untracked:-0}" =~ ^[0-9]+$ ]] && (( untracked > 0 )) && [[ "$G673_REASON" == "init" ]]; then
      G673_QUEUE_BUSY=1
      G673_REASON="untracked_issues"
    fi
  fi
fi

idle_iso=$(idle_last_iso_from_stamp "$stamp_idle")
idle_age=$(idle_iso_age_seconds "${idle_iso:-}")
emit "idle_stamp: ${idle_iso:-never} age_s=${idle_age}"
if [[ -n "$idle_iso" ]] && (( idle_age < INTERVAL_S )) && [[ "$G673_REASON" == "init" ]]; then
  G673_INTERVAL_WAIT=1
  G673_REASON="interval"
fi

OPEN_014=0 OPEN_015=0 OPEN_016=0 OPEN_018=0
if [[ "${IDLE_IMPROVE_SKIP_GH:-0}" == "1" ]]; then
  OPEN_014="${IDLE_FAKE_OPEN_014:-0}"
  OPEN_015="${IDLE_FAKE_OPEN_015:-0}"
  OPEN_016="${IDLE_FAKE_OPEN_016:-0}"
  OPEN_018="${IDLE_FAKE_OPEN_018:-0}"
else
  OPEN_014=$(gh_open_label_count console-error)
  OPEN_015=$(gh_open_label_count code-review)
  OPEN_016=$(gh_open_label_count security-police)
  OPEN_018=$(gh_open_label_count design-review)
  if [[ "$OPEN_014" == "-1" || "$OPEN_015" == "-1" || "$OPEN_016" == "-1" || "$OPEN_018" == "-1" ]]; then
    G673_OK=0
    if [[ "$G673_REASON" == "init" ]]; then
      G673_REASON="gh_unavailable"
    fi
  fi
fi
OPEN_019=$(code_scanning_open)
PAUSE_008=$(enhancement_pause)
emit "open_console_error: ${OPEN_014}"
emit "open_code_review: ${OPEN_015}"
emit "open_security_police: ${OPEN_016}"
emit "open_design_review: ${OPEN_018}"
emit "open_code_scanning_alerts: ${OPEN_019}"
emit "g008_new_backlog_pause: ${PAUSE_008}"

age_008=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_008")")
age_014=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_014")")
age_015=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_015")")
age_016=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_016")")
age_018=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_018")")
age_019=$(idle_iso_age_seconds "$(idle_last_iso_from_stamp "$stamp_019")")
emit "age_s_008=${age_008} 014=${age_014} 015=${age_015} 016=${age_016} 018=${age_018} 019=${age_019}"

recent=0
for a in "$age_008" "$age_014" "$age_015" "$age_016" "$age_018" "$age_019"; do
  if (( a < RECENT_S )); then
    recent=1
    break
  fi
done
emit "candidate_stamped_recently: ${recent}"
if (( recent == 1 )) && [[ "$G673_REASON" == "init" ]]; then
  G673_REASON="cadence_recent"
fi

eligible=()
consider() {
  local id="$1" age="$2" blocked="$3" extra_ok="$4"
  local ok=1
  [[ "$blocked" == "1" ]] && ok=0
  [[ "$extra_ok" == "0" ]] && ok=0
  (( age < MIN_S )) && ok=0
  emit "candidate ${id}: age_s=${age} blocked=${blocked} extra_ok=${extra_ok} eligible=${ok}"
  if (( ok == 1 )); then
    eligible+=("${id}:${age}")
  fi
}

# extra_ok: 008 not paused; 019 only when alerts exist; others always extra_ok=1
consider 008 "$age_008" 0 "$([[ "$PAUSE_008" == "1" ]] && echo 0 || echo 1)"
consider 014 "$age_014" "$([[ "${OPEN_014}" != "0" ]] && echo 1 || echo 0)" 1
consider 015 "$age_015" "$([[ "${OPEN_015}" != "0" ]] && echo 1 || echo 0)" 1
consider 016 "$age_016" "$([[ "${OPEN_016}" != "0" ]] && echo 1 || echo 0)" 1
consider 018 "$age_018" "$([[ "${OPEN_018}" != "0" ]] && echo 1 || echo 0)" 1
consider 019 "$age_019" 0 "$([[ "${OPEN_019}" != "0" ]] && echo 1 || echo 0)"

PICK=""
if ((${#eligible[@]} > 0)); then
  PICK=$(idle_pick_oldest "${eligible[@]}")
fi
emit "eligible: ${eligible[*]:-none}"
emit "pick: ${PICK:-none}"

if [[ "$G673_REASON" == "init" ]]; then
  if [[ -z "$PICK" ]]; then
    G673_REASON="no_eligible_reviewer"
  else
    G673_IDLE=1
    G673_RUN=1
    G673_PICK="$PICK"
    G673_REASON="idle_pick"
  fi
fi

emit "=== Preflight summary ==="
emit "G673_OK=${G673_OK}"
emit "G673_RUN=${G673_RUN}"
emit "G673_IDLE=${G673_IDLE}"
emit "G673_PICK=${G673_PICK}"
emit "G673_REASON=${G673_REASON}"
emit "G673_QUEUE_BUSY=${G673_QUEUE_BUSY}"
emit "G673_INTERVAL_WAIT=${G673_INTERVAL_WAIT}"
exit 0
