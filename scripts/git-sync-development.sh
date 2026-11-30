#!/usr/bin/env bash
# Sync local checkout with origin/development (fetch + pull --rebase).
# Use before agents or humans edit/commit so concurrent pushes are integrated.
# Skip entirely: AGENT_GIT_SYNC=0
#
# Stamp-only dirty trees (reviewer time-of-last-review / last-scan.json) are
# restored before pull so --autostash cannot leave unresolved conflicts
# (amvara3 2026-11 incident). Unmerged paths write tmp/agent-git-sync-blocked.txt
# (exit 2) for the watchdog to escalate.
#
# CHANGELOG.md: long-lived agent WIP often edits [Unreleased] while upstream
# also appends there. pull --autostash then leaves UU forever. Default:
# park local-only Unreleased bullets before pull, reapply after; if only
# CHANGELOG.md is unmerged, auto-union both sides (AGENT_GIT_SYNC_CHANGELOG_AUTO=0
# disables).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

BLOCK_FILE="${AGENT_GIT_SYNC_BLOCK_FILE:-$ROOT/tmp/agent-git-sync-blocked.txt}"
CHANGELOG_PARK="${AGENT_GIT_SYNC_CHANGELOG_PARK:-$ROOT/tmp/agent-changelog-unreleased.park}"
CHANGELOG_HELPER="$ROOT/scripts/git-sync-merge-changelog.py"

if [[ "${AGENT_GIT_SYNC:-1}" == "0" ]]; then
  exit 0
fi

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  echo "git-sync-development: not a git repository: $ROOT" >&2
  exit 1
fi

clear_block_stamp() {
  rm -f "$BLOCK_FILE"
}

write_block_stamp() {
  local reason="${1:-unknown}"
  local now first_ts
  now="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  mkdir -p "$(dirname "$BLOCK_FILE")"
  # Keep first_ts across rewrites so the watchdog age does not reset every
  # failed sync (loop rewrites this file each cycle while conflicts remain).
  first_ts=""
  if [[ -f "$BLOCK_FILE" ]]; then
    first_ts="$(grep -E '^first_ts=' "$BLOCK_FILE" 2>/dev/null | head -1 | cut -d= -f2- || true)"
    if [[ -z "${first_ts}" ]]; then
      first_ts="$(grep -E '^ts=' "$BLOCK_FILE" 2>/dev/null | head -1 | cut -d= -f2- || true)"
    fi
  fi
  if [[ -z "${first_ts}" ]]; then
    first_ts="${now}"
  fi
  {
    echo "first_ts=${first_ts}"
    echo "ts=${now}"
    echo "reason=${reason}"
    echo "cwd=${ROOT}"
    echo "branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo '?')"
    echo "--- git status -sb ---"
    git status -sb 2>/dev/null || true
    echo "--- unmerged ---"
    git diff --name-only --diff-filter=U 2>/dev/null || true
  } >"$BLOCK_FILE"
  echo "git-sync-development: wrote blocker stamp ${BLOCK_FILE} (${reason}; first_ts=${first_ts})" >&2
}

has_unmerged_paths() {
  local u
  u="$(git diff --name-only --diff-filter=U 2>/dev/null || true)"
  [[ -n "${u}" ]]
}

unmerged_paths_list() {
  git diff --name-only --diff-filter=U 2>/dev/null || true
}

changelog_auto_enabled() {
  [[ "${AGENT_GIT_SYNC_CHANGELOG_AUTO:-1}" != "0" ]] && [[ -f "$CHANGELOG_HELPER" ]]
}

# If the only unmerged path is CHANGELOG.md, union Unreleased bullets and stage.
try_auto_resolve_changelog_only() {
  changelog_auto_enabled || return 1
  local u
  u="$(unmerged_paths_list | tr '\n' ' ' | xargs)"
  [[ "$u" == "CHANGELOG.md" ]] || return 1
  echo "git-sync-development: auto-resolving CHANGELOG.md-only conflict (Unreleased union)"
  python3 "$CHANGELOG_HELPER" resolve-unmerged --changelog CHANGELOG.md || return 1
  git add CHANGELOG.md
  return 0
}

# Avoid putting CHANGELOG.md into autostash: park local-only Unreleased lines, restore file.
park_and_restore_changelog_if_dirty() {
  changelog_auto_enabled || return 0
  if ! git diff --name-only HEAD -- CHANGELOG.md 2>/dev/null | grep -qx 'CHANGELOG.md' \
    && ! git diff --name-only --cached -- CHANGELOG.md 2>/dev/null | grep -qx 'CHANGELOG.md'; then
    return 0
  fi
  if has_unmerged_paths; then
    return 0
  fi
  echo "git-sync-development: parking local CHANGELOG Unreleased bullets before pull"
  python3 "$CHANGELOG_HELPER" park-local --changelog CHANGELOG.md --park-file "$CHANGELOG_PARK" || true
  git restore --worktree --staged -- CHANGELOG.md 2>/dev/null \
    || git checkout -- CHANGELOG.md 2>/dev/null \
    || true
}

reapply_parked_changelog() {
  changelog_auto_enabled || return 0
  [[ -f "$CHANGELOG_PARK" ]] || return 0
  echo "git-sync-development: reapplying parked CHANGELOG Unreleased bullets"
  python3 "$CHANGELOG_HELPER" reapply-parked --changelog CHANGELOG.md --park-file "$CHANGELOG_PARK" || true
}

# Same allowlist as agents2/pos-cursor-loop.sh committer stamp-only path.
is_stamp_allowlist_path() {
  case "$1" in
    agents2/001-gh-reviewer/time-of-last-review.txt) return 0 ;;
    agents2/005-marketing-repos-reviewer/time-of-last-review.txt) return 0 ;;
    agents2/005-marketing-repos-reviewer/last-scan.json) return 0 ;;
    agents2/008-enhancement-reviewer/time-of-last-review.txt) return 0 ;;
    agents2/008-enhancement-reviewer/last-scan.json) return 0 ;;
    agents2/011-upstream-monitor/time-of-last-review.txt) return 0 ;;
    agents2/011-upstream-monitor/last-scan.json) return 0 ;;
    *) return 1 ;;
  esac
}

changed_paths() {
  {
    git diff --name-only HEAD 2>/dev/null || true
    git diff --name-only --cached 2>/dev/null || true
    git ls-files --others --exclude-standard 2>/dev/null || true
  } | sort -u
}

# If every dirty path is a reviewer stamp, discard local stamp edits so pull
# does not need autostash (avoids stash-pop conflicts on those files).
discard_stamp_only_dirt() {
  local f had=0
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    if ! is_stamp_allowlist_path "$f"; then
      return 1
    fi
    had=1
  done < <(changed_paths)
  ((had == 1)) || return 1
  echo "git-sync-development: discarding stamp-only local dirt before pull"
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
      git restore --worktree --staged -- "$f" 2>/dev/null \
        || git checkout -- "$f" 2>/dev/null \
        || true
    else
      rm -f "$f"
    fi
  done < <(changed_paths)
  return 0
}

if has_unmerged_paths; then
  if try_auto_resolve_changelog_only; then
    echo "git-sync-development: CHANGELOG-only conflict cleared before pull"
  else
    write_block_stamp "unmerged-before-pull"
    echo "git-sync-development: unmerged paths present — resolve conflicts, then re-run sync" >&2
    git diff --name-only --diff-filter=U >&2 || true
    exit 2
  fi
fi

git fetch origin

if ! git rev-parse --verify --quiet origin/development >/dev/null; then
  echo "git-sync-development: origin/development missing after fetch" >&2
  exit 1
fi

current="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
if [[ "$current" != "development" ]]; then
  if git show-ref --verify --quiet refs/heads/development; then
    git checkout development
  else
    git checkout -b development origin/development
  fi
fi

discard_stamp_only_dirt || true
park_and_restore_changelog_if_dirty

if ! git pull --rebase --autostash origin development; then
  if has_unmerged_paths; then
    if try_auto_resolve_changelog_only; then
      echo "git-sync-development: CHANGELOG-only conflict cleared after pull; retrying sync status"
    else
      write_block_stamp "unmerged-after-pull-autostash"
      echo "git-sync-development: pull left unmerged paths (often autostash conflict)" >&2
      exit 2
    fi
  else
    echo "git-sync-development: git pull --rebase --autostash failed" >&2
    exit 1
  fi
fi

if has_unmerged_paths; then
  if try_auto_resolve_changelog_only; then
    echo "git-sync-development: CHANGELOG-only conflict cleared after pull success path"
  else
    write_block_stamp "unmerged-after-pull-success-path"
    echo "git-sync-development: unmerged paths after pull" >&2
    exit 2
  fi
fi

reapply_parked_changelog

if has_unmerged_paths; then
  write_block_stamp "unmerged-after-changelog-reapply"
  echo "git-sync-development: unmerged paths after CHANGELOG reapply" >&2
  exit 2
fi

clear_block_stamp
exit 0
