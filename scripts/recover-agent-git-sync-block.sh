#!/usr/bin/env bash
# Clear a stuck agent-host git sync (tmp/agent-git-sync-blocked.txt).
#
# Use when the watchdog opens agent-loop-blocker: git-sync, or when
# ./scripts/git-sync-development.sh exits 2 with unmerged paths.
#
# Local (on the blocked host):
#   ./scripts/recover-agent-git-sync-block.sh
#
# Remote (from a machine with SSH, e.g. operator laptop -> amvara9):
#   AGENT_GIT_SYNC_REMOTE_HOST=amvara9 \
#   AGENT_GIT_SYNC_REMOTE_PATH=/development/pos \
#     ./scripts/recover-agent-git-sync-block.sh
#
# Default recovery: abort merge/rebase, hard-reset the index/worktree to HEAD
# for tracked files, then re-run git-sync-development.sh. Untracked files are
# left in place unless AGENT_GIT_SYNC_RECOVER_CLEAN_UNTRACKED=1.
# On hosts that must stay on master after sync (production checkout), set
# AGENT_GIT_SYNC_RETURN_BRANCH=master.
#
# Disable auto-invoke from the watchdog with AGENT_GIT_SYNC_AUTO_RECOVER=0.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE_HOST="${AGENT_GIT_SYNC_REMOTE_HOST:-}"
REMOTE_PATH="${AGENT_GIT_SYNC_REMOTE_PATH:-/development/pos}"
RETURN_BRANCH="${AGENT_GIT_SYNC_RETURN_BRANCH:-}"
CLEAN_UNTRACKED="${AGENT_GIT_SYNC_RECOVER_CLEAN_UNTRACKED:-0}"
SSH_OPTS=(${AGENT_GIT_SYNC_SSH_OPTS:--o BatchMode=yes -o ConnectTimeout=10})

if [[ -n "${REMOTE_HOST}" ]]; then
  echo "recover-agent-git-sync-block: remote ${REMOTE_HOST}:${REMOTE_PATH}" >&2
  # shellcheck disable=SC2029
  exec ssh "${SSH_OPTS[@]}" "${REMOTE_HOST}" \
    "cd $(printf '%q' "${REMOTE_PATH}") && \
     AGENT_GIT_SYNC_RETURN_BRANCH=$(printf '%q' "${RETURN_BRANCH}") \
     AGENT_GIT_SYNC_RECOVER_CLEAN_UNTRACKED=$(printf '%q' "${CLEAN_UNTRACKED}") \
     ./scripts/recover-agent-git-sync-block.sh"
fi

cd "$ROOT"

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "recover-agent-git-sync-block: not a git repository: $ROOT" >&2
  exit 1
fi

BLOCK_FILE="${AGENT_GIT_SYNC_BLOCK_FILE:-$ROOT/tmp/agent-git-sync-blocked.txt}"

echo "recover-agent-git-sync-block: cwd=$ROOT branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo '?')" >&2
git status -sb >&2 || true

git merge --abort >/dev/null 2>&1 || true
git rebase --abort >/dev/null 2>&1 || true
git am --abort >/dev/null 2>&1 || true
git cherry-pick --abort >/dev/null 2>&1 || true

git reset --hard HEAD

if [[ "${CLEAN_UNTRACKED}" == "1" ]]; then
  git clean -fd --exclude=config.env --exclude=.env --exclude=.secrets --exclude=tmp --exclude=back/uploads
fi

rm -f "$BLOCK_FILE"

if ! ./scripts/git-sync-development.sh; then
  echo "recover-agent-git-sync-block: git-sync-development.sh still failed" >&2
  exit 2
fi

if [[ -n "${RETURN_BRANCH}" ]]; then
  current="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  if [[ "${current}" != "${RETURN_BRANCH}" ]]; then
    echo "recover-agent-git-sync-block: returning to ${RETURN_BRANCH}" >&2
    git fetch origin "${RETURN_BRANCH}" || true
    if git show-ref --verify --quiet "refs/heads/${RETURN_BRANCH}"; then
      git checkout "${RETURN_BRANCH}"
    else
      git checkout -b "${RETURN_BRANCH}" "origin/${RETURN_BRANCH}"
    fi
    git reset --hard "origin/${RETURN_BRANCH}"
  fi
fi

if [[ -f "$BLOCK_FILE" ]]; then
  echo "recover-agent-git-sync-block: stamp still present after sync" >&2
  exit 2
fi

echo "recover-agent-git-sync-block: ok (stamp cleared, sync exit 0)" >&2
if [[ -x "$ROOT/scripts/watchdog-pos-cursor-loop.sh" ]]; then
  "$ROOT/scripts/watchdog-pos-cursor-loop.sh" --status || true
fi
exit 0
