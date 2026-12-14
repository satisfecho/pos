#!/usr/bin/env bash
# Prune remote wip/agent-host-autoshelve-* backup branches.
# Policy (docs/agent-loop.md): keep only the newest N shelves as short backups.
#
# Usage (from repo root):
#   ./scripts/prune-agent-host-autoshelve-branches.sh
#   AGENT_AUTOSHELVE_KEEP=2 ./scripts/prune-agent-host-autoshelve-branches.sh
#   AGENT_AUTOSHELVE_KEEP=0 ./scripts/prune-agent-host-autoshelve-branches.sh
#   AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1 ./scripts/prune-agent-host-autoshelve-branches.sh
#
# Environment:
#   AGENT_AUTOSHELVE_PRUNE=0           Disable (exit 0).
#   AGENT_AUTOSHELVE_KEEP              Keep newest N branches (default: 2).
#                                      0 = delete all matching remotes after a merge
#                                      review (still never master/development/human WIP).
#   AGENT_AUTOSHELVE_PRUNE_DRY_RUN=1   List deletes only; no push/delete.
#   AGENT_AUTOSHELVE_PRUNE_LOCAL=1     Also delete matching local branches (default: 1).
#
# Safety: only deletes refs matching wip/agent-host-autoshelve-YYYYMMDDTHHMMZ.
# Never touches master, development, gilberto-dev, or other WIP names.
# Keep-N is a rolling backup, not a merge-base check. Confirm unique product
# work already landed on development before KEEP=0.
#
# Exit: 0 = ok (including nothing to prune / disabled); 1 = error.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ "${AGENT_AUTOSHELVE_PRUNE:-1}" == "0" ]]; then
  echo "prune-agent-host-autoshelve: skip (AGENT_AUTOSHELVE_PRUNE=0)"
  exit 0
fi

KEEP="${AGENT_AUTOSHELVE_KEEP:-2}"
DRY_RUN="${AGENT_AUTOSHELVE_PRUNE_DRY_RUN:-0}"
PRUNE_LOCAL="${AGENT_AUTOSHELVE_PRUNE_LOCAL:-1}"

if ! [[ "$KEEP" =~ ^[0-9]+$ ]]; then
  echo "prune-agent-host-autoshelve: AGENT_AUTOSHELVE_KEEP must be an integer >= 0 (got: ${KEEP})" >&2
  exit 1
fi

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "prune-agent-host-autoshelve: not a git repository: $ROOT" >&2
  exit 1
fi

# Timestamp suffix makes lexicographic sort == chronological.
PATTERN='^wip/agent-host-autoshelve-[0-9]{8}T[0-9]{4}Z$'

git fetch origin --prune 2>/dev/null || git fetch origin 2>/dev/null || true

# grep exits 1 on no matches; with pipefail that would abort before the
# empty-inventory path. Treat no-match as an empty list (exit 0).
BRANCHES="$(
  git branch -r --list 'origin/wip/agent-host-autoshelve-*' 2>/dev/null \
    | sed 's/^[* ]*//; s|^origin/||' \
    | { grep -E "$PATTERN" || true; } \
    | sort -u
)"

if [[ -z "${BRANCHES}" ]]; then
  echo "prune-agent-host-autoshelve: no matching remote branches"
  exit 0
fi

TOTAL="$(printf '%s\n' "$BRANCHES" | grep -c . || true)"
KEEP_COUNT="$KEEP"
if (( TOTAL < KEEP_COUNT )); then
  KEEP_COUNT="$TOTAL"
fi
END_KEEP_START=$(( TOTAL - KEEP_COUNT ))

echo "prune-agent-host-autoshelve: remote=${TOTAL} keep=${KEEP_COUNT} dry_run=${DRY_RUN}"

DELETED=0
KEPT=0
i=0
while IFS= read -r b; do
  [[ -z "$b" ]] && continue
  if (( i >= END_KEEP_START )); then
    echo "  keep  origin/${b}"
    KEPT=$((KEPT + 1))
  else
    echo "  delete origin/${b}"
    if [[ "$DRY_RUN" == "1" ]]; then
      DELETED=$((DELETED + 1))
    else
      if git push origin --delete "$b"; then
        DELETED=$((DELETED + 1))
      else
        echo "prune-agent-host-autoshelve: WARN: failed to delete origin/${b}" >&2
      fi
      if [[ "$PRUNE_LOCAL" == "1" ]]; then
        git branch -D "$b" 2>/dev/null || true
      fi
    fi
  fi
  i=$((i + 1))
done <<< "$BRANCHES"

if [[ "$DRY_RUN" != "1" ]]; then
  git fetch origin --prune 2>/dev/null || true
fi

echo "prune-agent-host-autoshelve: done kept=${KEPT} deleted=${DELETED}"
exit 0
