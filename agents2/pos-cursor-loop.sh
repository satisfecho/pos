#!/usr/bin/env bash
# POS agent loop orchestrator (mac-stats-reviewer style). Run from repo root:
#   ./agents2/pos-cursor-loop.sh [COMMAND]
# or:
#   cd agents2 && ./pos-cursor-loop.sh [COMMAND]
#
# Starts Docker stack: use ./run.sh -dev at repo root (separate from this file).
# Requires: cursor-agent on PATH for steps that invoke it (001 can skip cursor when local; committer uses cursor by default — AGENT_COMMITTER_USE_CURSOR default 1; see AGENT_001_LOCAL_LOG_REVIEWER, AGENT_COMMITTER_LOCAL).
#
# Task dir: agents2/tasks/ (sibling of this script).

set -euo pipefail

SCRIPTDIR="$(cd "$(dirname "$0")" && pwd)"
TASKDIR="${SCRIPTDIR}/tasks"
REPO_ROOT="$(cd "${SCRIPTDIR}/.." && pwd)"
sleepminutes="${AGENT_LOOP_SLEEP_MINUTES:-5}"
# macOS sleep(1) uses seconds only; convert minutes → seconds.
sleepseconds=$((sleepminutes * 60))
_tdir="${TMPDIR:-/tmp}"
_tdir="${_tdir%/}"
AGENT_LOOP_TMP="${AGENT_LOOP_TMP:-${_tdir}/pos-agent-loop}"
unset _tdir
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"
LAST_REVIEW_FILE="${SCRIPTDIR}/001-gh-reviewer/time-of-last-review.txt"
MKT_REVIEW_FILE="${SCRIPTDIR}/005-marketing-repos-reviewer/time-of-last-review.txt"
MKT_PREFLIGHT="${REPO_ROOT}/scripts/marketing-repos-preflight.sh"
ENH_REVIEW_FILE="${SCRIPTDIR}/008-enhancement-reviewer/time-of-last-review.txt"
ENH_PREFLIGHT="${REPO_ROOT}/scripts/enhancement-reviewer-preflight.sh"
UPSTREAM_PREFLIGHT="${REPO_ROOT}/scripts/upstream-repos-preflight.sh"
WEEKLY_BLOG_PREFLIGHT="${REPO_ROOT}/scripts/weekly-blog-preflight.sh"
CONSOLE_REVIEW_PREFLIGHT="${REPO_ROOT}/scripts/console-reviewer-preflight.sh"
CODE_REVIEW_PREFLIGHT="${REPO_ROOT}/scripts/code-reviewer-preflight.sh"
SECURITY_POLICE_PREFLIGHT="${REPO_ROOT}/scripts/security-police-preflight.sh"
DEPENDABOT_STEWARD_PREFLIGHT="${REPO_ROOT}/scripts/dependabot-steward-preflight.sh"
DEPENDABOT_STEWARD_LOCAL="${REPO_ROOT}/scripts/dependabot-steward.sh"
DESIGN_REVIEW_PREFLIGHT="${REPO_ROOT}/scripts/design-review-preflight.sh"
CODE_SCANNING_FIXER_PREFLIGHT="${REPO_ROOT}/scripts/code-scanning-fixer-preflight.sh"
IDLE_IMPROVE_PREFLIGHT="${REPO_ROOT}/scripts/idle-improvement-preflight.sh"
FEAT_PREFLIGHT="${REPO_ROOT}/scripts/agent-feat-waiting-human-preflight.sh"
FEAT_STALE_REJECT="${REPO_ROOT}/scripts/agent-feat-stale-waiting-reject.sh"


# Host role: full coding loop (default) vs production ops (logs + alert only).
# amvara9 should use AGENT_LOOP_MODE=prod-ops so /development/pos stays on master.
apply_agent_loop_mode() {
  local mode="${AGENT_LOOP_MODE:-full}"
  case "$mode" in
    full|"")
      AGENT_LOOP_MODE=full
      ;;
    prod-ops|prod_ops|prod)
      AGENT_LOOP_MODE=prod-ops
      # Never checkout development on the production tree.
      AGENT_GIT_SYNC=0
      AGENT_PROMOTE=0
      export AGENT_GIT_SYNC AGENT_PROMOTE AGENT_LOOP_MODE
      echo "----- AGENT_LOOP_MODE=prod-ops (logs + severe-log alert only; no git-sync-development, no coding, no promote)"
      ;;
    *)
      echo "ERROR: unknown AGENT_LOOP_MODE=${mode} (use full or prod-ops)" >&2
      exit 1
      ;;
  esac
}

is_prod_ops_mode() {
  [[ "${AGENT_LOOP_MODE:-full}" == "prod-ops" ]]
}

cd "$SCRIPTDIR" || exit 1

# Stale GITHUB_TOKEN/GH_TOKEN in the environment override gh keyring auth and cause 401s.
# If env tokens are present but gh cannot authenticate, drop them so keyring (gh auth login) works.
ensure_gh_auth_env() {
  command -v gh >/dev/null 2>&1 || return 0
  if [[ -z "${GITHUB_TOKEN:-}${GH_TOKEN:-}" ]]; then
    return 0
  fi
  if gh api user -q .login >/dev/null 2>&1; then
    return 0
  fi
  echo "----- gh: GITHUB_TOKEN/GH_TOKEN present but invalid (401) — unsetting so keyring auth can be used" >&2
  unset GITHUB_TOKEN GH_TOKEN
  if gh api user -q .login >/dev/null 2>&1; then
    echo "----- gh: authenticated via keyring as $(gh api user -q .login 2>/dev/null || echo '?')" >&2
  else
    echo "----- gh: still not authenticated after unsetting env tokens — run: gh auth login" >&2
  fi
}
ensure_gh_auth_env

have_cursor_agent() {
  command -v cursor-agent >/dev/null 2>&1
}

# Wall-clock limit for cursor-agent (seconds). 0 = no limit (AGENT_CURSOR_TIMEOUT=0).
# Per-step overrides: AGENT_TESTER_TIMEOUT_MINUTES (default 38), AGENT_FEAT_TIMEOUT_MINUTES,
# AGENT_CODER_TIMEOUT_MINUTES; else AGENT_CURSOR_TIMEOUT_MINUTES (default 25).
cursor_agent_timeout_seconds_for() {
  local step="${1:-default}"
  if [[ "${AGENT_CURSOR_TIMEOUT:-1}" == "0" ]]; then
    echo 0
    return 0
  fi
  local mins
  case "$step" in
    testing) mins="${AGENT_TESTER_TIMEOUT_MINUTES:-32}" ;;
    feat) mins="${AGENT_FEAT_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-25}}" ;;
    coding) mins="${AGENT_CODER_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-25}}" ;;
    handoff) mins="${AGENT_HANDOFF_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-20}}" ;;
    closing) mins="${AGENT_CLOSING_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-20}}" ;;
    committer) mins="${AGENT_COMMITTER_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-20}}" ;;
    log|marketing|enhancement|upstream|blog|console|code-review|security-police|dependabot|design-review|code-scanning) mins="${AGENT_REVIEWER_TIMEOUT_MINUTES:-${AGENT_CURSOR_TIMEOUT_MINUTES:-25}}" ;;
    *) mins="${AGENT_CURSOR_TIMEOUT_MINUTES:-25}" ;;
  esac
  echo $((mins * 60))
}

# Run cursor-agent with a wall-clock cap so the loop never blocks 30+ minutes on a hung step.
# Always pin --workspace to REPO_ROOT so MCP/node does not inherit Downloads/Desktop cwd (macOS TCC).
# Always pin --model (default auto) so loops do not inherit a sticky non-Auto CLI selection.
invoke_cursor_agent() {
  local step="$1"
  shift
  local secs
  secs=$(cursor_agent_timeout_seconds_for "$step")
  local model="${AGENT_CURSOR_MODEL:-auto}"
  local -a ca_args=(--model "$model" --trust --workspace "$REPO_ROOT" "$@")
  if ((secs <= 0)); then
    (cd "$REPO_ROOT" && cursor-agent "${ca_args[@]}")
    return $?
  fi
  local mins=$((secs / 60))
  echo "cursor-agent model=${model} wall-clock limit: ${mins}m (${secs}s, step=${step}; AGENT_CURSOR_TIMEOUT=0 disables)" >&2
  if command -v timeout >/dev/null 2>&1; then
    (cd "$REPO_ROOT" && timeout --preserve-status --foreground "$secs" cursor-agent "${ca_args[@]}")
    return $?
  fi
  if command -v gtimeout >/dev/null 2>&1; then
    (cd "$REPO_ROOT" && gtimeout --preserve-status --foreground "$secs" cursor-agent "${ca_args[@]}")
    return $?
  fi
  # macOS / minimal env: poll and SIGTERM, then SIGKILL
  (cd "$REPO_ROOT" && cursor-agent "${ca_args[@]}") &
  local pid=$!
  local waited=0
  while kill -0 "$pid" 2>/dev/null && ((waited < secs)); do
    sleep 1
    waited=$((waited + 1))
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "cursor-agent: no GNU timeout on PATH — sending SIGTERM after ${secs}s" >&2
    kill -TERM "$pid" 2>/dev/null || true
    sleep 3
    kill -KILL "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
    return 124
  fi
  wait "$pid"
}

# True if issue #num is already referenced in a root-level task file (dedupe hint for 001 preflight).
issue_linked_in_root_tasks() {
  local num="$1"
  local f bn
  shopt -s nullglob
  for f in "$TASKDIR"/*.md; do
    bn=$(basename "$f")
    [[ "$bn" == "README.md" ]] && continue
    if grep -qE "#${num}([^0-9]|$)|/issues/${num}([^0-9]|$)" "$f" 2>/dev/null; then
      shopt -u nullglob
      return 0
    fi
  done
  shopt -u nullglob
  return 1
}

# True if GHSA id is already tracked for 001 advisory preflight:
# root agents2/tasks/*.md, archived done/**/*.md, or a GitHub issue (any state)
# whose body contains the marker "security-advisory: <GHSA>" (when gh is available).
# Published advisories stay "published" forever; closed security FEATs live under done/.
advisory_linked_in_root_tasks() {
  local ghsa="$1"
  local f bn n
  [[ -n "$ghsa" ]] || return 1
  shopt -s nullglob
  for f in "$TASKDIR"/*.md; do
    bn=$(basename "$f")
    [[ "$bn" == "README.md" ]] && continue
    if grep -qiF "$ghsa" "$f" 2>/dev/null; then
      shopt -u nullglob
      return 0
    fi
  done
  shopt -u nullglob
  # Archived CLOSED/REJECTED tasks (bounded recursive grep; *.md only).
  if [[ -d "$TASKDIR/done" ]] && grep -RqiF --include='*.md' "$ghsa" "$TASKDIR/done" 2>/dev/null; then
    return 0
  fi
  # Optional durable marker on a tracking issue (open or closed).
  if command -v gh >/dev/null 2>&1 && [[ -n "${GH_REPO:-}" ]]; then
    n=$(gh issue list --repo "$GH_REPO" --state all -L 1 \
      --search "\"security-advisory: ${ghsa}\"" \
      --json number -q 'length' 2>/dev/null || true)
    if [[ "${n:-0}" =~ ^[1-9][0-9]*$ ]]; then
      return 0
    fi
  fi
  return 1
}

# ISO timestamp from the *latest* stamp line in time-of-last-review.txt, or empty.
# File is append-only (then rotated); using head -1 left docker logs --since stuck on
# the first ever stamp and re-escalated stale ASGI hits (#491 / #486).
# grep exits 1 when no match; with set -o pipefail that must not fail the caller.
last_review_iso_utc() {
  [[ -f "$LAST_REVIEW_FILE" ]] || return 0
  grep -oE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$LAST_REVIEW_FILE" 2>/dev/null \
    | tail -1 || true
}

# True if gh stderr file looks like auth failure (401, bad token, not logged in).
gh_stderr_looks_like_auth_failure() {
  local f="$1"
  [[ -f "$f" ]] || return 1
  grep -qiE '401|Bad credentials|bad credentials|not authenticated|Authentication failed|HTTP 401|must be authenticated|not logged in|gh auth login|could not authenticate|invalid.*token' "$f" 2>/dev/null
}

# Write GitHub + Docker log digest for 001; set G001_* variables for gating.
# G001_GH_OK: 1 if gh produced an open-issues list (issue list or api fallback); 0 if gh missing or both failed.
# G001_GH_AUTH_FAILED: 1 if gh stderr indicated 401 / bad credentials (so the loop can warn loudly).
# G001_UNTRACKED_ISSUES: count of open issues with no #NN / issues/NN link in root tasks (0 if gh failed).
# G001_UNTRACKED_ADVISORIES: count of open repo security advisories (triage/draft/published)
# with no GHSA in root tasks, done/** archive, or a security-advisory: tracking issue.
# G001_LOG_SIGNALS: 1 if heuristic incident lines found in recent container logs.
# G001_SEVERE_LOG_SIGNALS: 1 if hits include standing ASGI / Internal Server (not TS/NG/404 noise).
prepare_001_preflight_context() {
  local ctx="$1"
  mkdir -p "$(dirname "$ctx")"
  G001_GH_OK=0
  G001_GH_AUTH_FAILED=0
  G001_UNTRACKED_ISSUES=0
  G001_UNTRACKED_ADVISORIES=0
  G001_LOG_SIGNALS=0
  G001_SEVERE_LOG_SIGNALS=0
  local utc
  utc=$(date -u "+%Y-%m-%dT%H:%M:%SZ")
  {
    echo "pos-agent-loop 001 preflight — $utc (UTC)"
    echo "repo: $GH_REPO  tasks: $TASKDIR"
    echo ""
    echo "=== GitHub (open issues, limit 40) ==="
  } >"$ctx"

  local gh_list_err gh_api_err gh_adv_err
  gh_list_err="$(dirname "$ctx")/gh-issue-list-stderr.$$"
  gh_api_err="$(dirname "$ctx")/gh-api-stderr.$$"
  gh_adv_err="$(dirname "$ctx")/gh-advisory-list-stderr.$$"
  rm -f "$gh_list_err" "$gh_api_err" "$gh_adv_err"

  if command -v gh >/dev/null 2>&1; then
    if gh issue list --repo "$GH_REPO" --state open -L 40 --json number,title,labels,url,updatedAt >>"$ctx" 2>"$gh_list_err"; then
      rm -f "$gh_list_err"
      G001_GH_OK=1
      local num untracked=0
      while IFS= read -r num; do
        [[ -z "${num:-}" ]] && continue
        if ! issue_linked_in_root_tasks "$num"; then
          untracked=$((untracked + 1))
          echo "UNTRACKED_IN_TASKS issue #$num" >>"$ctx"
        fi
      done < <(gh issue list --repo "$GH_REPO" --state open -L 40 --json number -q '.[].number' 2>/dev/null || true)
      G001_UNTRACKED_ISSUES=$untracked
    else
      {
        echo "(gh issue list failed — see stderr below — trying REST fallback)"
        echo "=== gh issue list stderr ==="
        cat "$gh_list_err" 2>/dev/null || true
      } >>"$ctx"
      if gh_stderr_looks_like_auth_failure "$gh_list_err"; then
        G001_GH_AUTH_FAILED=1
      fi
      rm -f "$gh_list_err"
      {
        echo ""
        echo "=== gh api fallback: repos/${GH_REPO}/issues?state=open&per_page=40 (no PRs) ==="
      } >>"$ctx"
      if gh api "repos/${GH_REPO}/issues?state=open&per_page=40" \
        --jq '.[] | select(.pull_request == null) | {number,title,labels:[.labels[].name],updatedAt,url}' >>"$ctx" 2>"$gh_api_err"; then
        rm -f "$gh_api_err"
        G001_GH_OK=1
        G001_GH_AUTH_FAILED=0
        local num2 untracked2=0
        while IFS= read -r num2; do
          [[ -z "${num2:-}" ]] && continue
          if ! issue_linked_in_root_tasks "$num2"; then
            untracked2=$((untracked2 + 1))
            echo "UNTRACKED_IN_TASKS issue #$num2" >>"$ctx"
          fi
        done < <(gh api "repos/${GH_REPO}/issues?state=open&per_page=40" --jq '.[] | select(.pull_request == null) | .number' 2>/dev/null || true)
        G001_UNTRACKED_ISSUES=$untracked2
      else
        {
          echo "(gh api fallback also failed — stderr:"
          cat "$gh_api_err" 2>/dev/null || true
          echo ")"
          echo "Fix: gh auth login, or GH_TOKEN with repo scope for private repos."
        } >>"$ctx"
        if gh_stderr_looks_like_auth_failure "$gh_api_err"; then
          G001_GH_AUTH_FAILED=1
        fi
        rm -f "$gh_api_err"
      fi
    fi

    {
      echo ""
      echo "=== GitHub (repository security advisories; open = triage|draft|published) ==="
    } >>"$ctx"
    if gh api "repos/${GH_REPO}/security-advisories" \
      --jq '.[] | select(.state == "triage" or .state == "draft" or .state == "published") | {ghsa_id,state,severity,summary,html_url,updated_at}' >>"$ctx" 2>"$gh_adv_err"; then
      local ghsa untracked_adv=0
      while IFS= read -r ghsa; do
        [[ -z "${ghsa:-}" ]] && continue
        if ! advisory_linked_in_root_tasks "$ghsa"; then
          untracked_adv=$((untracked_adv + 1))
          echo "UNTRACKED_IN_TASKS advisory $ghsa" >>"$ctx"
        fi
      done < <(gh api "repos/${GH_REPO}/security-advisories" \
        --jq '.[] | select(.state == "triage" or .state == "draft" or .state == "published") | .ghsa_id' 2>/dev/null || true)
      G001_UNTRACKED_ADVISORIES=$untracked_adv
      rm -f "$gh_adv_err"
    else
      {
        echo "(gh security-advisories list failed — stderr below)"
        cat "$gh_adv_err" 2>/dev/null || true
        echo "Note: needs repo security advisory read access (same gh auth as issues when available)."
      } >>"$ctx"
      if gh_stderr_looks_like_auth_failure "$gh_adv_err"; then
        G001_GH_AUTH_FAILED=1
      fi
      rm -f "$gh_adv_err"
    fi
  else
    echo "(gh not on PATH — cannot list issues or security advisories)" >>"$ctx"
  fi

  {
    echo ""
    echo "=== Docker log incident heuristics (pos-front, pos-back, pos-haproxy, pos-postgres) ==="
  } >>"$ctx"

  # Cap append-only 001 stamp so lookback stays recent (same pattern as 008).
  if [[ -x "${REPO_ROOT}/scripts/rotate-001-time-of-last-review.sh" ]]; then
    "${REPO_ROOT}/scripts/rotate-001-time-of-last-review.sh" >/dev/null 2>&1 || true
  fi

  local last_iso
  last_iso=$(last_review_iso_utc)
  # Hard cap lookback so a stale stamp (or long Docker buffer) cannot keep matching
  # already-fixed Exception in ASGI lines after a severe issue was closed (#492 / #491).
  local max_h="${AGENT_001_LOG_LOOKBACK_MAX_HOURS:-24}"
  if [[ -n "$last_iso" ]] && [[ "$max_h" =~ ^[0-9]+$ ]] && (( max_h > 0 )); then
    local cutoff
    cutoff=$(date -u -d "${max_h} hours ago" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
      || date -u -v-"${max_h}"H +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
      || true)
    if [[ -n "$cutoff" ]] && [[ "$last_iso" < "$cutoff" ]]; then
      last_iso="$cutoff"
    fi
  fi
  local log_args=()
  if [[ -n "$last_iso" ]]; then
    log_args=(--since "$last_iso")
  else
    log_args=(--tail 800)
  fi

  if docker info >/dev/null 2>&1; then
    local c raw hits
    for c in pos-front pos-back pos-haproxy pos-postgres; do
      if docker inspect "$c" >/dev/null 2>&1; then
        echo "" >>"$ctx"
        echo "--- $c (${log_args[*]}) ---" >>"$ctx"
        raw=$(docker logs "$c" "${log_args[@]}" 2>&1 || true)
        hits=$(printf '%s\n' "$raw" | grep -iE \
          'traceback|Exception in ASGI|Internal Server|Application bundle generation failed|TS[0-9]{4}|NG[0-9]{4}|\bFATAL\b' \
          | head -n 80 || true)
        if [[ -z "$hits" ]]; then
          hits=$(printf '%s\n' "$raw" | grep -E ' [45][0-9][0-9] ' | grep -vE ':[0-9]{5} -' | head -n 80 || true)
        fi
        if [[ -n "$hits" ]]; then
          G001_LOG_SIGNALS=1
          if printf '%s\n' "$hits" | grep -qiE 'Exception in ASGI|Internal Server'; then
            G001_SEVERE_LOG_SIGNALS=1
          fi
          printf '%s\n' "$hits" >>"$ctx"
        else
          echo "(no heuristic matches in sampled window)" >>"$ctx"
        fi
      else
        echo "" >>"$ctx"
        echo "--- $c (container not present) ---" >>"$ctx"
      fi
    done
  else
    echo "Docker not available or not running — log pass skipped." >>"$ctx"
  fi

  {
    echo ""
    echo "=== Preflight summary ==="
    echo "G001_GH_OK=$G001_GH_OK G001_GH_AUTH_FAILED=$G001_GH_AUTH_FAILED G001_UNTRACKED_ISSUES=$G001_UNTRACKED_ISSUES G001_UNTRACKED_ADVISORIES=$G001_UNTRACKED_ADVISORIES G001_LOG_SIGNALS=$G001_LOG_SIGNALS G001_SEVERE_LOG_SIGNALS=$G001_SEVERE_LOG_SIGNALS"
  } >>"$ctx"
}

# After prepare_001_preflight_context: should we invoke cursor-agent for 001?
should_run_001_cursor_agent() {
  if [[ "${AGENT_001_SKIP_PREFLIGHT:-0}" == "1" ]]; then
    return 0
  fi
  if [[ "${AGENT_LOG_REVIEWER_ALWAYS:-0}" == "1" ]]; then
    return 0
  fi
  if [[ "$G001_LOG_SIGNALS" == "1" ]]; then
    # Standing ASGI / Internal Server must not be silently skipped (#477).
    if [[ "${G001_SEVERE_LOG_SIGNALS:-0}" == "1" ]]; then
      return 0
    fi
    # Default: do not spend cursor-agent on log-only noise when GitHub queue is empty.
    if [[ "${AGENT_001_LOCAL_LOG_REVIEWER:-1}" != "0" ]] && [[ "$G001_GH_OK" == "1" ]] \
      && [[ "${G001_UNTRACKED_ISSUES:-0}" -eq 0 ]] && [[ "${G001_UNTRACKED_ADVISORIES:-0}" -eq 0 ]]; then
      return 1
    fi
    return 0
  fi
  if [[ "$G001_GH_OK" == "1" ]] && [[ "${G001_UNTRACKED_ISSUES:-0}" -gt 0 ]]; then
    return 0
  fi
  if [[ "${G001_UNTRACKED_ADVISORIES:-0}" -gt 0 ]]; then
    return 0
  fi
  if [[ "$G001_GH_OK" == "0" ]] && [[ "${AGENT_001_RUN_WHEN_GH_UNKNOWN:-0}" == "1" ]]; then
    return 0
  fi
  return 1
}

# True when local LLM triage can run: llama.cpp OpenAI API up (/v1/models) + python3, or Ollama with ≥1 model.
# Disable triage entirely with AGENT_001_OLLAMA_LOG_TRIAGE=0.
# Ollama checks use OLLAMA_HOST (default http://127.0.0.1:11434) to match scripts/agent-ollama-log-triage.sh.
local_llm_triage_available() {
  [[ "${AGENT_001_OLLAMA_LOG_TRIAGE:-}" != "0" ]] || return 1
  local base="${LLAMA_CPP_BASE_URL:-http://127.0.0.1:8080/v1}"
  local oh="${OLLAMA_HOST:-http://127.0.0.1:11434}"
  base="${base%/}"
  if curl -sfS -m 3 -o /dev/null "${base}/models" 2>/dev/null && command -v python3 >/dev/null 2>&1; then
    return 0
  fi
  if command -v ollama >/dev/null 2>&1 && OLLAMA_HOST="$oh" ollama list 2>/dev/null | tail -n +2 | head -1 | grep -q '[[:graph:]]'; then
    return 0
  fi
  return 1
}

# If only Docker heuristics fired (no untracked issues/advisories), local LLM may clear G001_LOG_SIGNALS.
# Default: Ollama first, then llama.cpp (AGENT_001_LLAMA_CPP_FIRST=1 for legacy llama-first order).
# Severe ASGI / Internal Server hits are never cleared by local triage (#477).
maybe_local_llm_downgrade_log_signals() {
  local ctx="$1"
  local ollama_model="${OLLAMA_MODEL:-Gemma4:latest}"
  local llama_model="${LLAMA_CPP_MODEL:-Bonsai-8B.gguf}"
  local llama_base="${LLAMA_CPP_BASE_URL:-http://127.0.0.1:8080/v1}"
  local triage_label
  if [[ "${AGENT_001_LLAMA_CPP_FIRST:-}" == "1" ]]; then
    triage_label="llama.cpp @ ${llama_base} (${llama_model}) → Ollama (${ollama_model})"
  else
    triage_label="Ollama (${ollama_model}) → llama.cpp @ ${llama_base} (${llama_model})"
  fi
  local_llm_triage_available || return 0
  [[ "$G001_LOG_SIGNALS" == "1" ]] || return 0
  [[ "${G001_UNTRACKED_ISSUES:-0}" -eq 0 ]] || return 0
  [[ "${G001_UNTRACKED_ADVISORIES:-0}" -eq 0 ]] || return 0
  if [[ "${G001_SEVERE_LOG_SIGNALS:-0}" == "1" ]]; then
    echo "----- 001 local LLM log triage: skip (severe ASGI/Internal Server — keep escalate path)"
    {
      echo ""
      echo "=== Local LLM log triage (${triage_label}) ==="
      echo "SKIPPED — G001_SEVERE_LOG_SIGNALS=1 (ASGI / Internal Server kept)."
    } >>"$ctx"
    return 0
  fi
  local triage_script="${REPO_ROOT}/scripts/agent-ollama-log-triage.sh"
  [[ -f "$triage_script" ]] || return 0
  echo "----- 001 local LLM log triage: auto (${triage_label})"
  set +e
  OLLAMA_MODEL="$ollama_model" bash "$triage_script" "$ctx"
  local trc=$?
  set -e
  if ((trc == 1)); then
    G001_LOG_SIGNALS=0
    echo "----- 001 local LLM log triage: SKIP (log heuristics downgraded by local model)"
    {
      echo ""
      echo "=== Local LLM log triage (${triage_label}) ==="
      echo "SKIP — Docker incident flag cleared (local triage)."
    } >>"$ctx"
  elif ((trc == 2)); then
    echo "----- 001 local LLM log triage: error or empty output — keeping Docker heuristics"
  fi
}

# When standing ASGI / Internal Server heuristics fire, open a tracking GitHub issue
# without waiting for cursor-agent (local log reviewer must not drop these).
maybe_escalate_severe_log_signals() {
  local ctx="$1"
  [[ "${G001_SEVERE_LOG_SIGNALS:-0}" == "1" ]] || return 0
  [[ "${AGENT_001_SEVERE_LOG_ESCALATE:-1}" != "0" ]] || return 0
  local esc="${REPO_ROOT}/scripts/agent-001-escalate-severe-logs.sh"
  [[ -x "$esc" || -f "$esc" ]] || return 0
  echo "----- 001 severe log escalate: ASGI/Internal Server → deterministic gh issue (if needed)"
  set +e
  AGENT_GH_REPO="$GH_REPO" bash "$esc" "$ctx"
  local erc=$?
  set -e
  if ((erc != 0)); then
    echo "----- 001 severe log escalate: script exited ${erc} (non-fatal; cursor may still run)" >&2
  fi
}

# Integrate latest origin/development before any step that may edit the repo.
sync_repo() {
  if [[ "${AGENT_GIT_SYNC:-1}" == "0" ]]; then
    echo "----- git sync (skip: AGENT_GIT_SYNC=0)"
    return 0
  fi
  echo "-----> git sync development $(date "+%Y-%m-%d %H:%M:%S") <----"
  local sync_rc=0
  set +e
  bash "${REPO_ROOT}/scripts/git-sync-development.sh"
  sync_rc=$?
  set -e
  if ((sync_rc != 0)); then
    echo "ERROR: git sync failed exit=${sync_rc} (conflicts, network, or missing origin/development). Resolve and retry." >&2
    if ((sync_rc == 2)); then
      echo "ERROR: unmerged / conflict state — stamp tmp/agent-git-sync-blocked.txt; watchdog escalates after AGENT_GIT_SYNC_BLOCK_ALERT_MINUTES (default 30)." >&2
    fi
    return 1
  fi
}

# Appended to reused reviewer prompts when 021 wakes them during an idle sweep (#673).
idle_sweep_suffix() {
  if [[ "${AGENT_IDLE_SWEEP:-0}" == "1" ]]; then
    printf '%s' " Idle improvement (#673): weekly/daily cadence is not required this run. Honor hard-skips, fingerprints, and caps. Do not file cosmetic or duplicate work. Stamp CLEAN / zero tasks is success."
  fi
}

# True if agents2/tasks/ root has ≥1 file matching any glob (e.g. NEW-*.md WIP-*.md).
any_root_task_glob() {
  shopt -s nullglob
  local g matches
  for g in "$@"; do
    matches=("$TASKDIR"/$g)
    if (( ${#matches[@]} > 0 )); then
      shopt -u nullglob
      return 0
    fi
  done
  shopt -u nullglob
  return 1
}

has_pos_repo_uncommitted_changes() {
  ( cd "$REPO_ROOT" && { ! git diff --quiet 2>/dev/null || ! git diff --staged --quiet 2>/dev/null; } )
}

# Paths changed vs HEAD plus untracked (excluding ignored), one per line.
committer_changed_paths() {
  ( cd "$REPO_ROOT" && {
    git diff --name-only HEAD 2>/dev/null || true
    git ls-files --others --exclude-standard 2>/dev/null || true
  } | sort -u )
}

# True when every changed path is an agents2 reviewer stamp/scan file (no product/docs/task work).
committer_paths_all_local_stamp_allowlist() {
  local f had=0
  while IFS= read -r f; do
    [[ -z "$f" ]] && continue
    had=1
    case "$f" in
      agents2/001-gh-reviewer/time-of-last-review.txt) ;;
      agents2/005-marketing-repos-reviewer/time-of-last-review.txt) ;;
      agents2/005-marketing-repos-reviewer/last-scan.json) ;;
      agents2/008-enhancement-reviewer/time-of-last-review.txt) ;;
      agents2/008-enhancement-reviewer/last-scan.json) ;;
      agents2/011-upstream-monitor/time-of-last-review.txt) ;;
      agents2/011-upstream-monitor/last-scan.json) ;;
      agents2/013-weekly-blog/time-of-last-review.txt) ;;
      agents2/013-weekly-blog/last-scan.json) ;;
      agents2/014-console-reviewer/time-of-last-review.txt) ;;
      agents2/014-console-reviewer/last-scan.json) ;;
      agents2/015-code-reviewer/time-of-last-review.txt) ;;
      agents2/015-code-reviewer/last-scan.json) ;;
      agents2/016-security-police/time-of-last-review.txt) ;;
      agents2/016-security-police/last-scan.json) ;;
      agents2/017-dependabot-steward/time-of-last-review.txt) ;;
      agents2/017-dependabot-steward/last-scan.json) ;;
      agents2/017-dependabot-steward/last-actions.json) ;;
      agents2/018-design-reviewer/time-of-last-review.txt) ;;
      agents2/018-design-reviewer/last-scan.json) ;;
      agents2/019-code-scanning-fixer/time-of-last-review.txt) ;;
      agents2/019-code-scanning-fixer/last-scan.json) ;;
      agents2/021-idle-improvement/time-of-last-review.txt) ;;
      agents2/021-idle-improvement/last-scan.json) ;;
      *) return 1 ;;
    esac
  done < <(committer_changed_paths)
  ((had == 1))
}

# When AGENT_COMMITTER_LOCAL is on and the dirty tree is stamp/scan-only: do not commit.
# Stamps stay local until a later commit that also includes real code/docs/task changes.
# Return 0: stamp-only handled (skip cursor-agent; no new commit).
# Return 1: not stamp-only / LOCAL off — continue to cursor-agent or manual.
committer_try_local_stamp_only() {
  [[ "${AGENT_COMMITTER_LOCAL:-1}" == "0" ]] && return 1
  if ! committer_paths_all_local_stamp_allowlist; then
    return 1
  fi
  echo "----- committer (local: stamp-only dirty tree — leave uncommitted; no cursor-agent)" >&2
  ( cd "$REPO_ROOT" && git status -sb ) || true
  return 0
}

# Non-stamp dirty path count (aligned with scripts/git-sync-development.sh).
# Used to stop stacking FEAT work before autoshelve can wipe the queue.
non_stamp_dirty_path_count() {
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
  done < <(committer_changed_paths)
  echo "$n"
}

# Before another FEAT slot: if the tree is already dirty, run committer first.
# If still above the soft gate, skip further FEAT this cycle (tester/committer drain).
# AGENT_FEAT_DIRT_GATE=0 disables. Default 25 (half of historical autoshelve 40).
feat_dirt_gate_ok() {
  local gate n
  gate="${AGENT_FEAT_DIRT_GATE:-25}"
  [[ "$gate" == "0" ]] && return 0
  n="$(non_stamp_dirty_path_count)"
  if (( n < gate )); then
    return 0
  fi
  echo "----- feature coding (FEAT): dirty paths=${n} ≥ gate=${gate} — running committer before next FEAT" >&2
  step_committer || true
  n="$(non_stamp_dirty_path_count)"
  if (( n < gate )); then
    echo "----- feature coding (FEAT): after committer dirty paths=${n} — continue" >&2
    return 0
  fi
  echo "----- feature coding (FEAT): still dirty paths=${n} ≥ gate=${gate} — skip remaining FEAT slots this cycle (drain via tester/committer)" >&2
  return 1
}

# After committer created a new commit, comment on linked GitHub issues (non-fatal).
committer_notify_github_issues_if_new_commit() {
  local before="${1:-}"
  local after
  [[ -n "$before" ]] || return 0
  after=$(cd "$REPO_ROOT" && git rev-parse HEAD 2>/dev/null) || return 0
  [[ "$before" != "$after" ]] || return 0
  if [[ -x "$REPO_ROOT/scripts/link-commit-to-github-issues.sh" ]]; then
    "$REPO_ROOT/scripts/link-commit-to-github-issues.sh" "$after" || true
  fi
}

# Only invoke agent if condition is true and prompt file exists.
# Usage: run_agent "description" "condition_cmd" "prompt_relative_path" "message" [step_key]
# step_key selects per-step timeout (testing, feat, coding, …); default "default".
run_agent() {
  local desc="$1" cond="$2" prompt="$3" msg="$4"
  local step="${5:-default}"
  local p="${SCRIPTDIR}/${prompt}"
  if [[ ! -f "$p" ]]; then
    echo "----- $desc (ERROR: missing prompt $prompt under agents2/ — see docs/agent-loop.md)" >&2
    # Coding with queued work must not silently no-op.
    if [[ "$step" == "coding" ]] && any_root_task_glob 'NEW-*.md' 'WIP-*.md'; then
      echo "ERROR: main coder prompt missing while NEW/WIP tasks exist: $p" >&2
      return 1
    fi
    return 0
  fi
  if ! have_cursor_agent; then
    echo "----- $desc (skip: cursor-agent not on PATH)"
    return 0
  fi
  if eval "$cond" 2>/dev/null; then
    echo "-----> $desc $(date "+%Y-%m-%d %H:%M:%S") <----"
    echo "starting cursor-agent with prompt: $prompt"
    echo "msg: $msg"
    echo "---"
    set +e
    invoke_cursor_agent "$step" --yolo -p "$p" "$msg"
    local _ca_rc=$?
    set -e
    if ((_ca_rc == 124)); then
      echo "----- $desc: cursor-agent TIMED OUT (wall-clock limit; continuing loop — non-fatal)" >&2
      echo "----- $desc: if a task stayed TESTING-/WIP-, the next cycle will retry or finish it" >&2
    elif ((_ca_rc != 0)); then
      echo "----- $desc: cursor-agent exited ${_ca_rc} (continuing loop — non-fatal)" >&2
    fi
  else
    echo "----- $desc (skip: nothing to do)"
  fi
  echo "<-- end of $desc $(date "+%Y-%m-%d %H:%M:%S") -->"
  echo "--------------------------------"
  echo ""
}

# One-line stamp when 001 skips cursor-agent (local log reviewer path).
append_001_local_no_cursor_stamp() {
  local ctx="$1"
  local iso line
  iso=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  line="${iso} UTC | 001 local (no cursor-agent) | FEAT: 0 | NEW: 0 | G001_GH_OK=${G001_GH_OK} G001_UNTRACKED_ISSUES=${G001_UNTRACKED_ISSUES} G001_UNTRACKED_ADVISORIES=${G001_UNTRACKED_ADVISORIES:-0} G001_LOG_SIGNALS=${G001_LOG_SIGNALS} | digest: ${ctx}"
  mkdir -p "$(dirname "$LAST_REVIEW_FILE")"
  printf '%s\n\n' "$line" >>"$LAST_REVIEW_FILE"
  if [[ -x "${REPO_ROOT}/scripts/rotate-001-time-of-last-review.sh" ]]; then
    "${REPO_ROOT}/scripts/rotate-001-time-of-last-review.sh" >/dev/null 2>&1 || true
  fi
  {
    echo ""
    echo "=== 001 cursor-agent skipped (local log reviewer) ==="
    echo "$line"
    echo "cursor-agent was not invoked: GitHub preflight succeeded, zero untracked issues, and AGENT_001_LOCAL_LOG_REVIEWER is not 0 (default 1). Set AGENT_001_LOCAL_LOG_REVIEWER=0 to allow cursor-agent when Docker log heuristics fire alone."
  } >>"$ctx"
}

warn_001_github_auth_if_needed() {
  local d="${AGENT_LOOP_TMP:-${TMPDIR:-/tmp}/pos-agent-loop}"
  if [[ "${G001_GH_AUTH_FAILED:-0}" == "1" ]]; then
    echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!" >&2
    echo "!!! 001 / GitHub: NOT AUTHENTICATED (401 / bad credentials or expired token). !!!" >&2
    echo "!!! Open issues are NOT visible to the preflight — no FEAT queue from GitHub. !!!" >&2
    echo "!!! Fix: gh auth login   or   export GH_TOKEN=<token with repo scope>          !!!" >&2
    echo "!!! Digest (gh stderr is in file): $d/001-latest-context.txt                    !!!" >&2
    echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!" >&2
  fi
}

step_log_reviewer() {
  echo "-----> log reviewer (001) <----"
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/001-latest-context.txt"
  prepare_001_preflight_context "$ctx"
  maybe_local_llm_downgrade_log_signals "$ctx"
  maybe_escalate_severe_log_signals "$ctx"
  echo "----- 001 preflight digest: $ctx"
  warn_001_github_auth_if_needed
  if is_prod_ops_mode; then
    echo "----- log reviewer (001) (prod-ops: preflight + severe-log escalate only; no cursor-agent, no FEAT/NEW intake)"
    return 0
  fi
  if should_run_001_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- log reviewer (001) (skip: cursor-agent not on PATH — this run wanted cursor-agent)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- log reviewer (001) (skip this run: git sync failed — loop continues)" >&2
      return 0
    fi
    prepare_001_preflight_context "$ctx"
    maybe_local_llm_downgrade_log_signals "$ctx"
    maybe_escalate_severe_log_signals "$ctx"
    warn_001_github_auth_if_needed
    if ! should_run_001_cursor_agent; then
      echo "----- log reviewer (001) (skip after sync+preflight: gate closed — e.g. local LLM downgraded logs only)"
      return 0
    fi
    local msg
    msg="Run 001: Read the preflight digest first (absolute path): $ctx
Then follow 001-gh-reviewer.md — (A) Security advisories first (triage/draft/published → tracking issue + FEAT, prefer over ordinary issues). (B) GitHub issues → up to 3 × FEAT-*.md total including advisory FEATs (dedupe as documented). (C) Docker logs → NEW-*.md only for real standing incidents (digest is heuristic; you may run docker logs yourself). gh comment/label. Task conventions: TASKS-README.md. Do your job."
    run_agent "log reviewer (001)" \
      "true" \
      "001-gh-reviewer.md" \
      "$msg" \
      "log"
  elif [[ "$G001_LOG_SIGNALS" == "1" ]] && [[ "${G001_SEVERE_LOG_SIGNALS:-0}" != "1" ]] \
    && [[ "$G001_GH_OK" == "1" ]] \
    && [[ "${G001_UNTRACKED_ISSUES:-0}" -eq 0 ]] && [[ "${G001_UNTRACKED_ADVISORIES:-0}" -eq 0 ]] \
    && [[ "${AGENT_001_LOCAL_LOG_REVIEWER:-1}" != "0" ]]; then
    echo "----- log reviewer (001) (skip cursor-agent: local log review — Docker heuristics only, GitHub ok, zero untracked issues/advisories; no severe ASGI/Internal Server)"
    append_001_local_no_cursor_stamp "$ctx"
  else
    echo "----- log reviewer (001) (skip: nothing for 001 — no open issues/advisories missing a task link, no log incident heuristics)"
    echo "----- Override: AGENT_LOG_REVIEWER_ALWAYS=1 or AGENT_001_SKIP_PREFLIGHT=1 (always invoke); AGENT_001_RUN_WHEN_GH_UNKNOWN=1 if gh failed but you still want a run; AGENT_001_LOCAL_LOG_REVIEWER=0 to invoke cursor-agent when only Docker heuristics fire. Severe ASGI/Internal Server always runs cursor (and optional escalate script)."
  fi
}

# G005_* set by scripts/marketing-repos-preflight.sh (sourced via eval of Summary lines).
prepare_005_preflight_context() {
  local ctx="$1"
  G005_GH_OK=0
  G005_GH_AUTH_FAILED=0
  G005_NEW_REPOS=0
  G005_CHANGED_REPOS=0
  G005_UNTRACKED_ISSUES=0
  G005_DEPLOY_CANDIDATES=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -x "$MKT_PREFLIGHT" ]]; then
    echo "G005 preflight script missing: $MKT_PREFLIGHT" >"$ctx"
    return 0
  fi
  MARKETING_PREFLIGHT_READONLY="${2:-0}" POS_REPO_ROOT="$REPO_ROOT" bash "$MKT_PREFLIGHT" "$ctx" || true
  local line
  while IFS= read -r line; do
    case "$line" in
      G005_GH_OK=*) eval "$line" 2>/dev/null || true ;;
      G005_GH_AUTH_FAILED=*) eval "$line" 2>/dev/null || true ;;
      G005_NEW_REPOS=*) eval "$line" 2>/dev/null || true ;;
      G005_CHANGED_REPOS=*) eval "$line" 2>/dev/null || true ;;
      G005_UNTRACKED_ISSUES=*) eval "$line" 2>/dev/null || true ;;
      G005_DEPLOY_CANDIDATES=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G005_' "$ctx" 2>/dev/null || true)
}

should_run_005_cursor_agent() {
  [[ "${AGENT_MARKETING_REVIEWER_ALWAYS:-0}" == "1" ]] && return 0
  [[ "${AGENT_005_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  [[ "${G005_GH_OK:-0}" != "1" ]] && return 1
  (( G005_NEW_REPOS + G005_CHANGED_REPOS + G005_UNTRACKED_ISSUES + G005_DEPLOY_CANDIDATES > 0 ))
}

step_marketing_repos() {
  echo "-----> marketing repos reviewer (005) <----"
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/005-latest-context.txt"
  prepare_005_preflight_context "$ctx" 1
  echo "----- 005 preflight digest: $ctx"
  if [[ "${G005_GH_AUTH_FAILED:-0}" == "1" ]]; then
    echo "!!! 005 / GitHub: auth failed — marketing repo scan incomplete. Fix gh auth login !!!" >&2
  fi
  if should_run_005_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- marketing repos (005) (skip: cursor-agent not on PATH)" >&2
      MARKETING_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" bash "$MKT_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
      return 0
    fi
    if ! sync_repo; then
      echo "----- marketing repos (005) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 005: Read the preflight digest first (absolute path): $ctx
Then follow 005-marketing-repos-reviewer.md — register new NNN_slug repos in config/marketing-sites.json, trigger deploy when bundles changed, create FEAT-MKT-* tasks for untracked issues in marketing repos (max 3). Task conventions: TASKS-README.md. Do your job."
    run_agent "marketing repos reviewer (005)" \
      "true" \
      "005-marketing-repos-reviewer.md" \
      "$msg" \
      "marketing"
    MARKETING_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" bash "$MKT_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
  else
    echo "----- marketing repos (005) (skip: no new/changed repos, deploy candidates, or untracked marketing issues)"
    echo "----- Override: AGENT_MARKETING_REVIEWER_ALWAYS=1 or AGENT_005_SKIP_PREFLIGHT=1"
    MARKETING_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" bash "$MKT_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
  fi
}

# G008_* set by scripts/enhancement-reviewer-preflight.sh (sourced via eval of Summary lines).
prepare_008_preflight_context() {
  local ctx="$1"
  G008_OK=0
  G008_DAYS_SINCE_LAST_REVIEW=999
  G008_WEEKLY_DUE=0
  G008_DOC_DRIFT=0
  G008_TASK_SIGNALS=0
  G008_DEMO_SIGNALS=0
  G008_SIGNALS=0
  G008_NEW_BACKLOG_PAUSE=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -x "$ENH_PREFLIGHT" ]]; then
    echo "G008 preflight script missing: $ENH_PREFLIGHT" >"$ctx"
    return 0
  fi
  ENHANCEMENT_PREFLIGHT_READONLY="${2:-1}" POS_REPO_ROOT="$REPO_ROOT" bash "$ENH_PREFLIGHT" "$ctx" || true
  local line
  while IFS= read -r line; do
    case "$line" in
      G008_OK=*) eval "$line" 2>/dev/null || true ;;
      G008_DAYS_SINCE_LAST_REVIEW=*) eval "$line" 2>/dev/null || true ;;
      G008_WEEKLY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G008_DOC_DRIFT=*) eval "$line" 2>/dev/null || true ;;
      G008_TASK_SIGNALS=*) eval "$line" 2>/dev/null || true ;;
      G008_DEMO_SIGNALS=*) eval "$line" 2>/dev/null || true ;;
      G008_NEW_BACKLOG_PAUSE=*) eval "$line" 2>/dev/null || true ;;
      G008_SIGNALS=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G008_' "$ctx" 2>/dev/null || true)
}

should_run_008_cursor_agent() {
  [[ "${AGENT_ENHANCEMENT_REVIEWER_ALWAYS:-0}" == "1" ]] && return 0
  [[ "${AGENT_008_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  # Drain deep NEW queue before minting more enhancement tasks.
  [[ "${G008_NEW_BACKLOG_PAUSE:-0}" == "1" ]] && return 1
  [[ "${G008_OK:-0}" != "1" ]] && return 1
  (( G008_WEEKLY_DUE + G008_DOC_DRIFT + G008_TASK_SIGNALS + G008_DEMO_SIGNALS > 0 ))
}

step_enhancement_reviewer() {
  echo "-----> enhancement reviewer (008) <----"
  local ctx="${AGENT_LOOP_TMP}/008-latest-context.txt"
  prepare_008_preflight_context "$ctx"
  echo "----- 008 preflight digest: $ctx"
  if should_run_008_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- enhancement (008) (skip: cursor-agent not on PATH)" >&2
      ENHANCEMENT_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" prepare_008_preflight_context "$ctx" 0
      return 0
    fi
    if ! sync_repo; then
      echo "----- enhancement (008) (skip: git sync failed)" >&2
      return 0
    fi
    local msg="Run 008: Read the preflight digest first (absolute path): $ctx
Then follow 008-enhancement-reviewer.md — weekly improvement sweep; create up to 3 FEAT-0-* or NEW-0-* tasks from SIGNAL lines (no bulk doc rewrites). If digest has PAUSE new_backlog, create 0 tasks. Task conventions: TASKS-README.md. Do your job.$(idle_sweep_suffix)"
    run_agent "enhancement reviewer (008)" \
      "true" \
      "008-enhancement-reviewer.md" \
      "$msg" \
      "enhancement"
    ENHANCEMENT_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" prepare_008_preflight_context "$ctx" 0
  else
    if [[ "${G008_NEW_BACKLOG_PAUSE:-0}" == "1" ]]; then
      echo "----- enhancement (008) (skip: PAUSE new_backlog — drain NEW-* via 002 coder first; AGENT_ENHANCEMENT_REVIEWER_ALWAYS=1 to force)"
    else
      echo "----- enhancement (008) (skip: weekly not due and no preflight signals; days=${G008_DAYS_SINCE_LAST_REVIEW:-?})"
      echo "----- Override: AGENT_ENHANCEMENT_REVIEWER_ALWAYS=1 or AGENT_008_SKIP_PREFLIGHT=1"
    fi
    ENHANCEMENT_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" prepare_008_preflight_context "$ctx" 0
  fi
}

# G011_* set by scripts/upstream-repos-preflight.sh (sourced via eval of Summary lines).
prepare_011_preflight_context() {
  local ctx="$1"
  G011_GH_OK=0
  G011_GH_AUTH_FAILED=0
  G011_DUE=0
  G011_CHANGES=0
  G011_BASELINE=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -x "$UPSTREAM_PREFLIGHT" ]]; then
    echo "G011 preflight script missing: $UPSTREAM_PREFLIGHT" >"$ctx"
    return 0
  fi
  UPSTREAM_PREFLIGHT_READONLY="${2:-1}" POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$UPSTREAM_PREFLIGHT" "$ctx" || true
  local line
  while IFS= read -r line; do
    case "$line" in
      G011_GH_OK=*) eval "$line" 2>/dev/null || true ;;
      G011_GH_AUTH_FAILED=*) eval "$line" 2>/dev/null || true ;;
      G011_DUE=*) eval "$line" 2>/dev/null || true ;;
      G011_CHANGES=*) eval "$line" 2>/dev/null || true ;;
      G011_BASELINE=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G011_' "$ctx" 2>/dev/null || true)
}

should_run_011_cursor_agent() {
  [[ "${AGENT_UPSTREAM_MONITOR_ALWAYS:-0}" == "1" ]] && return 0
  [[ "${AGENT_011_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  [[ "${G011_GH_OK:-0}" != "1" ]] && return 1
  [[ "${G011_DUE:-0}" != "1" ]] && return 1
  (( G011_CHANGES > 0 ))
}

step_upstream_monitor() {
  echo "-----> upstream monitor (011) <----"
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/011-latest-context.txt"
  prepare_011_preflight_context "$ctx" 1
  echo "----- 011 preflight digest: $ctx"
  if [[ "${G011_GH_AUTH_FAILED:-0}" == "1" ]]; then
    echo "!!! 011 / GitHub: auth failed — upstream scan incomplete. Fix gh auth login !!!" >&2
  fi
  if should_run_011_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- upstream monitor (011) (skip: cursor-agent not on PATH)" >&2
      UPSTREAM_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$UPSTREAM_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
      return 0
    fi
    if ! sync_repo; then
      echo "----- upstream monitor (011) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 011: Read the preflight digest first (absolute path): $ctx
Then follow 011-upstream-monitor.md — for relevant CHANGE lines only, open at most one satisfecho/pos issue per watched project (max 3) with an upstream-watch dedupe key and a short adaptation goal. Do not port code. Do not create FEAT/NEW tasks. Stamp agents2/011-upstream-monitor/time-of-last-review.txt. Do your job."
    run_agent "upstream monitor (011)" \
      "true" \
      "011-upstream-monitor.md" \
      "$msg" \
      "upstream"
    UPSTREAM_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$UPSTREAM_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
  else
    if [[ "${G011_DUE:-0}" != "1" ]]; then
      echo "----- upstream monitor (011) (skip: interval not elapsed)"
    else
      echo "----- upstream monitor (011) (skip: no upstream changes since last scan; baseline=${G011_BASELINE:-0})"
    fi
    echo "----- Override: AGENT_UPSTREAM_MONITOR_ALWAYS=1 or AGENT_011_SKIP_PREFLIGHT=1 or UPSTREAM_WATCH_FORCE=1"
    if [[ "${G011_DUE:-0}" == "1" && "${G011_GH_OK:-0}" == "1" && "${G011_CHANGES:-0}" -eq 0 ]]; then
      UPSTREAM_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$UPSTREAM_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
    fi
  fi
}

# G013_* set by scripts/weekly-blog-preflight.sh
prepare_013_preflight_context() {
  local ctx="$1"
  G013_OK=0
  G013_DAYS_SINCE_LAST_REVIEW=999
  G013_WEEKLY_DUE=0
  G013_MATERIAL=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -x "$WEEKLY_BLOG_PREFLIGHT" ]]; then
    echo "G013 preflight script missing: $WEEKLY_BLOG_PREFLIGHT" >"$ctx"
    return 0
  fi
  WEEKLY_BLOG_PREFLIGHT_READONLY="${2:-1}" POS_REPO_ROOT="$REPO_ROOT" bash "$WEEKLY_BLOG_PREFLIGHT" "$ctx" || true
  local line
  while IFS= read -r line; do
    case "$line" in
      G013_OK=*) eval "$line" 2>/dev/null || true ;;
      G013_DAYS_SINCE_LAST_REVIEW=*) eval "$line" 2>/dev/null || true ;;
      G013_WEEKLY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G013_MATERIAL=*) eval "$line" 2>/dev/null || true ;;
      G013_CHANGELOG_HITS=*) eval "$line" 2>/dev/null || true ;;
      G013_CLOSED_HITS=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G013_' "$ctx" 2>/dev/null || true)
}

should_run_013_cursor_agent() {
  [[ "${AGENT_WEEKLY_BLOG_ALWAYS:-0}" == "1" ]] && return 0
  [[ "${AGENT_013_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  [[ "${G013_OK:-0}" != "1" ]] && return 1
  [[ "${G013_WEEKLY_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_weekly_blog() {
  echo "-----> weekly blog (013) <----"
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/013-latest-context.txt"
  prepare_013_preflight_context "$ctx" 1
  echo "----- 013 preflight digest: $ctx"
  if should_run_013_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- weekly blog (013) (skip: cursor-agent not on PATH)" >&2
      WEEKLY_BLOG_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" bash "$WEEKLY_BLOG_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
      return 0
    fi
    if ! sync_repo; then
      echo "----- weekly blog (013) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 013: Read the preflight digest first (absolute path): $ctx
Then follow 013-weekly-blog.md — if material, publish at most one English post under front/public/news/ (update index.json + sitemap). If empty week, open a needs-human issue (Discord only when POS_NEWS_DISCORD_WEBHOOK_URL is set). Do not invent filler. Stamp agents2/013-weekly-blog/time-of-last-review.txt. Do your job."
    run_agent "weekly blog (013)" \
      "true" \
      "013-weekly-blog.md" \
      "$msg" \
      "blog"
    WEEKLY_BLOG_PREFLIGHT_READONLY=0 POS_REPO_ROOT="$REPO_ROOT" bash "$WEEKLY_BLOG_PREFLIGHT" "$ctx" >/dev/null 2>&1 || true
  else
    if [[ "${G013_WEEKLY_DUE:-0}" != "1" ]]; then
      echo "----- weekly blog (013) (skip: weekly not due; days=${G013_DAYS_SINCE_LAST_REVIEW:-?})"
    else
      echo "----- weekly blog (013) (skip: preflight not OK)"
    fi
    echo "----- Override: AGENT_WEEKLY_BLOG_ALWAYS=1 or AGENT_013_SKIP_PREFLIGHT=1"
  fi
}

# G014_* set by scripts/console-reviewer-preflight.sh
prepare_014_preflight_context() {
  local ctx="$1"
  G014_OK=0
  G014_DAYS_SINCE_LAST_REVIEW=999
  G014_WEEKLY_DUE=0
  G014_OPEN_CONSOLE_ISSUES=0
  G014_SKIP_OPEN=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -f "$CONSOLE_REVIEW_PREFLIGHT" ]]; then
    echo "G014 preflight script missing: $CONSOLE_REVIEW_PREFLIGHT" >"$ctx"
    return 0
  fi
  CONSOLE_REVIEWER_PREFLIGHT_READONLY="${2:-1}" POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$CONSOLE_REVIEW_PREFLIGHT" "$ctx" || true
  while IFS= read -r line; do
    case "$line" in
      G014_OK=*) eval "$line" 2>/dev/null || true ;;
      G014_DAYS_SINCE_LAST_REVIEW=*) eval "$line" 2>/dev/null || true ;;
      G014_WEEKLY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G014_OPEN_CONSOLE_ISSUES=*) eval "$line" 2>/dev/null || true ;;
      G014_SKIP_OPEN=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G014_' "$ctx" 2>/dev/null || true)
}

should_run_014_cursor_agent() {
  [[ "${AGENT_CONSOLE_REVIEWER_ALWAYS:-0}" == "1" ]] && {
    [[ "${G014_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${AGENT_014_SKIP_PREFLIGHT:-0}" == "1" ]] && {
    [[ "${G014_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${G014_OK:-0}" != "1" ]] && return 1
  [[ "${G014_SKIP_OPEN:-0}" == "1" ]] && return 1
  [[ "${G014_WEEKLY_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_console_reviewer() {
  echo "-----> console reviewer (014) <----"
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/014-latest-context.txt"
  prepare_014_preflight_context "$ctx" 1
  echo "----- 014 preflight digest: $ctx"
  if [[ "${G014_SKIP_OPEN:-0}" == "1" ]]; then
    echo "----- console reviewer (014) (skip: ${G014_OPEN_CONSOLE_ISSUES:-?} open console-error issue(s) — avoid duplicates)"
    echo "----- Override only with AGENT_014_ALLOW_WITH_OPEN=1 (still prefer fixing open issues first)"
    return 0
  fi
  if should_run_014_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- console reviewer (014) (skip: cursor-agent not on PATH)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- console reviewer (014) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 014: Read the preflight digest first (absolute path): $ctx
Then follow 014-console-reviewer.md — if open console-error issues, stop (dedupe). Else run front/scripts/test-console-clean.mjs with CONSOLE_CLEAN_JSON under tmp/, open at most 3 console-error issues for new fingerprints (body key console-review: <fp>), or stamp CLEAN. Stamp agents2/014-console-reviewer/time-of-last-review.txt. Do your job.$(idle_sweep_suffix)"
    run_agent "console reviewer (014)" \
      "true" \
      "014-console-reviewer.md" \
      "$msg" \
      "console"
  else
    if [[ "${G014_WEEKLY_DUE:-0}" != "1" ]]; then
      echo "----- console reviewer (014) (skip: weekly not due; days=${G014_DAYS_SINCE_LAST_REVIEW:-?})"
    else
      echo "----- console reviewer (014) (skip: preflight not OK)"
    fi
    echo "----- Override: AGENT_CONSOLE_REVIEWER_ALWAYS=1 or AGENT_014_SKIP_PREFLIGHT=1"
  fi
}

# G015_* set by scripts/code-reviewer-preflight.sh
prepare_015_preflight_context() {
  local ctx="$1"
  G015_OK=0
  G015_DAYS_SINCE_LAST_REVIEW=999
  G015_WEEKLY_DUE=0
  G015_OPEN_CODE_REVIEW_ISSUES=0
  G015_SKIP_OPEN=0
  if [[ ! -f "$CODE_REVIEW_PREFLIGHT" ]]; then
    echo "G015 preflight script missing: $CODE_REVIEW_PREFLIGHT" >"$ctx"
    return 0
  fi
  CODE_REVIEWER_PREFLIGHT_READONLY=1 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" \
    bash "$CODE_REVIEW_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G015_OK=*) eval "$line" 2>/dev/null || true ;;
      G015_DAYS_SINCE_LAST_REVIEW=*) eval "$line" 2>/dev/null || true ;;
      G015_WEEKLY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G015_OPEN_CODE_REVIEW_ISSUES=*) eval "$line" 2>/dev/null || true ;;
      G015_SKIP_OPEN=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G015_' "$ctx" 2>/dev/null || true)
}

should_run_015_cursor_agent() {
  if [[ "${AGENT_CODE_REVIEWER_ALWAYS:-0}" == "1" ]]; then
    [[ "${G015_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  fi
  [[ "${AGENT_015_SKIP_PREFLIGHT:-0}" == "1" ]] && {
    [[ "${G015_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${G015_OK:-0}" != "1" ]] && return 1
  [[ "${G015_SKIP_OPEN:-0}" == "1" ]] && return 1
  [[ "${G015_WEEKLY_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_code_reviewer() {
  echo "-----> code reviewer (015) <----"
  apply_agent_loop_mode
  local ctx="${AGENT_LOOP_TMP}/015-latest-context.txt"
  prepare_015_preflight_context "$ctx"
  echo "----- 015 preflight digest: $ctx"
  if [[ "${G015_SKIP_OPEN:-0}" == "1" ]]; then
    echo "----- code reviewer (015) (skip: ${G015_OPEN_CODE_REVIEW_ISSUES:-?} open code-review issue(s) — avoid duplicates)"
    echo "----- Override only with AGENT_015_ALLOW_WITH_OPEN=1 (still prefer fixing open issues first)"
    return 0
  fi
  if should_run_015_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- code reviewer (015) (skip: cursor-agent not on PATH)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- code reviewer (015) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 015: Read the preflight digest first (absolute path): $ctx
Then follow 015-code-reviewer.md — if open code-review issues, stop (dedupe). Else review recent commits/paths in the digest (security, concrete bugs, real duplication). Open at most 2 code-review issues (body key code-review: <fp>) or stamp CLEAN. Think before filing. Stamp agents2/015-code-reviewer/time-of-last-review.txt. Do your job.$(idle_sweep_suffix)"
    run_agent "code reviewer (015)" \
      "true" \
      "015-code-reviewer.md" \
      "$msg" \
      "code-review"
  else
    if [[ "${G015_WEEKLY_DUE:-0}" != "1" ]]; then
      echo "----- code reviewer (015) (skip: weekly not due; days=${G015_DAYS_SINCE_LAST_REVIEW:-?})"
    else
      echo "----- code reviewer (015) (skip: preflight not OK)"
    fi
    echo "----- Override: AGENT_CODE_REVIEWER_ALWAYS=1 or AGENT_015_SKIP_PREFLIGHT=1"
  fi
}

# G016_* set by scripts/security-police-preflight.sh
prepare_016_preflight_context() {
  local ctx="$1"
  G016_OK=0
  G016_DAYS_SINCE_LAST_REVIEW=999
  G016_WEEKLY_DUE=0
  G016_OPEN_SECURITY_POLICE_ISSUES=0
  G016_SKIP_OPEN=0
  if [[ ! -f "$SECURITY_POLICE_PREFLIGHT" ]]; then
    echo "G016 preflight script missing: $SECURITY_POLICE_PREFLIGHT" >"$ctx"
    return 0
  fi
  SECURITY_POLICE_PREFLIGHT_READONLY=1 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" \
    bash "$SECURITY_POLICE_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G016_OK=*) eval "$line" 2>/dev/null || true ;;
      G016_DAYS_SINCE_LAST_REVIEW=*) eval "$line" 2>/dev/null || true ;;
      G016_WEEKLY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G016_OPEN_SECURITY_POLICE_ISSUES=*) eval "$line" 2>/dev/null || true ;;
      G016_SKIP_OPEN=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G016_' "$ctx" 2>/dev/null || true)
}

should_run_016_cursor_agent() {
  if [[ "${AGENT_SECURITY_POLICE_ALWAYS:-0}" == "1" ]]; then
    [[ "${G016_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  fi
  [[ "${AGENT_016_SKIP_PREFLIGHT:-0}" == "1" ]] && {
    [[ "${G016_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${G016_OK:-0}" != "1" ]] && return 1
  [[ "${G016_SKIP_OPEN:-0}" == "1" ]] && return 1
  [[ "${G016_WEEKLY_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_security_police() {
  echo "-----> security police (016) <----"
  apply_agent_loop_mode
  local ctx="${AGENT_LOOP_TMP}/016-latest-context.txt"
  prepare_016_preflight_context "$ctx"
  echo "----- 016 preflight digest: $ctx"
  if [[ "${G016_SKIP_OPEN:-0}" == "1" ]]; then
    echo "----- security police (016) (skip: ${G016_OPEN_SECURITY_POLICE_ISSUES:-?} open security-police issue(s) - avoid duplicates)"
    echo "----- Override only with AGENT_016_ALLOW_WITH_OPEN=1 (still prefer fixing open issues first)"
    return 0
  fi
  if should_run_016_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- security police (016) (skip: cursor-agent not on PATH)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- security police (016) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 016: Read the preflight digest first (absolute path): $ctx
Then follow 016-security-police.md - if open security-police issues, stop (dedupe). Else review hot paths in the digest (tenant IDOR, authz, payments, public surfaces, secrets). Open at most 2 issues (labels security + security-police, body key security-police: <fp>) or stamp CLEAN. No exploit PoCs. Stamp agents2/016-security-police/time-of-last-review.txt. Do your job.$(idle_sweep_suffix)"
    run_agent "security police (016)" \
      "true" \
      "016-security-police.md" \
      "$msg" \
      "security-police"
  else
    if [[ "${G016_WEEKLY_DUE:-0}" != "1" ]]; then
      echo "----- security police (016) (skip: weekly not due; days=${G016_DAYS_SINCE_LAST_REVIEW:-?})"
    else
      echo "----- security police (016) (skip: preflight not OK)"
    fi
    echo "----- Override: AGENT_SECURITY_POLICE_ALWAYS=1 or AGENT_016_SKIP_PREFLIGHT=1"
  fi
}

# G017_* set by scripts/dependabot-steward-preflight.sh
prepare_017_preflight_context() {
  local ctx="$1"
  G017_OK=0
  G017_OPEN_COUNT=0
  G017_CONFLICT_COUNT=0
  G017_FAILED_CI_COUNT=0
  G017_NEEDS_REBASE=0
  G017_NEEDS_CURSOR=0
  G017_NEEDS_MERGE=0
  G017_MERGE_CANDIDATE=""
  G017_DUE=0
  if [[ ! -f "$DEPENDABOT_STEWARD_PREFLIGHT" ]]; then
    echo "G017 preflight script missing: $DEPENDABOT_STEWARD_PREFLIGHT" >"$ctx"
    return 0
  fi
  DEPENDABOT_STEWARD_PREFLIGHT_READONLY=1 POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" \
    bash "$DEPENDABOT_STEWARD_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G017_OK=*) eval "$line" 2>/dev/null || true ;;
      G017_OPEN_COUNT=*) eval "$line" 2>/dev/null || true ;;
      G017_CONFLICT_COUNT=*) eval "$line" 2>/dev/null || true ;;
      G017_FAILED_CI_COUNT=*) eval "$line" 2>/dev/null || true ;;
      G017_NEEDS_REBASE=*) eval "$line" 2>/dev/null || true ;;
      G017_NEEDS_CURSOR=*) eval "$line" 2>/dev/null || true ;;
      G017_NEEDS_MERGE=*) eval "$line" 2>/dev/null || true ;;
      G017_MERGE_CANDIDATE=*) eval "$line" 2>/dev/null || true ;;
      G017_DUE=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G017_' "$ctx" 2>/dev/null || true)
}

should_run_017_cursor_agent() {
  if [[ "${AGENT_DEPENDABOT_STEWARD_ALWAYS:-0}" == "1" ]]; then
    return 0
  fi
  [[ "${AGENT_017_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  [[ "${AGENT_017_CURSOR:-1}" == "0" ]] && return 1
  [[ "${G017_OK:-0}" != "1" ]] && return 1
  [[ "${G017_NEEDS_CURSOR:-0}" != "1" ]] && return 1
  return 0
}

step_dependabot_steward() {
  echo "-----> dependabot steward (017) <----"
  apply_agent_loop_mode
  if is_prod_ops_mode; then
    echo "----- dependabot steward (017) (skip: prod-ops)"
    return 0
  fi
  if [[ "${AGENT_DEPENDABOT_STEWARD:-1}" == "0" ]]; then
    echo "----- dependabot steward (017) (skip: AGENT_DEPENDABOT_STEWARD=0)"
    return 0
  fi
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/017-latest-context.txt"
  prepare_017_preflight_context "$ctx"
  echo "----- 017 preflight digest: $ctx (open=${G017_OPEN_COUNT:-0} conflict=${G017_CONFLICT_COUNT:-0} failed_ci=${G017_FAILED_CI_COUNT:-0} merge_candidate=${G017_MERGE_CANDIDATE:-none})"
  if [[ "${G017_DUE:-0}" != "1" ]]; then
    echo "----- dependabot steward (017) (skip: no open Dependabot PRs)"
    return 0
  fi
  # Deterministic: rebase comments + at most one safe squash-merge per cycle.
  if [[ -f "$DEPENDABOT_STEWARD_LOCAL" ]]; then
    POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$DEPENDABOT_STEWARD_LOCAL" "$ctx" || true
  else
    echo "----- dependabot steward (017) WARN: local script missing: $DEPENDABOT_STEWARD_LOCAL" >&2
  fi
  if should_run_017_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- dependabot steward (017) (skip cursor: cursor-agent not on PATH; local steward already ran)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- dependabot steward (017) (skip cursor: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 017: Read the preflight digest first (absolute path): $ctx
Then follow 017-dependabot-steward.md. Work ONLY on Dependabot PRs. Prefer @dependabot rebase / recreate. Local steward already merges one safe patch/minor when green. Do NOT create GitHub issues. Do not merge major bumps. Cap 3 PRs. Stamp agents2/017-dependabot-steward/time-of-last-review.txt. Do your job."
    run_agent "dependabot steward (017)" \
      "true" \
      "017-dependabot-steward.md" \
      "$msg" \
      "dependabot"
  else
    echo "----- dependabot steward (017) (cursor skip: no stuck conflict / daily CI pass not due; local steward handled rebase/merge if needed)"
    echo "----- Override: AGENT_DEPENDABOT_STEWARD_ALWAYS=1 or AGENT_017_SKIP_PREFLIGHT=1"
  fi
}

# G018_* set by scripts/design-review-preflight.sh
prepare_018_preflight_context() {
  local ctx="$1"
  G018_OK=0
  G018_DAILY_DUE=0
  G018_OPEN_DESIGN_ISSUES=0
  G018_SKIP_OPEN=0
  G018_SURFACE_ID=""
  G018_SURFACE_PATH=""
  G018_SURFACE_AUTH=""
  G018_SURFACE_VIEWPORT=""
  if [[ ! -f "$DESIGN_REVIEW_PREFLIGHT" ]]; then
    echo "G018 preflight script missing: $DESIGN_REVIEW_PREFLIGHT" >"$ctx"
    return 0
  fi
  POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$DESIGN_REVIEW_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G018_OK=*) eval "$line" 2>/dev/null || true ;;
      G018_DAILY_DUE=*) eval "$line" 2>/dev/null || true ;;
      G018_OPEN_DESIGN_ISSUES=*) eval "$line" 2>/dev/null || true ;;
      G018_SKIP_OPEN=*) eval "$line" 2>/dev/null || true ;;
      G018_SURFACE_ID=*) eval "$line" 2>/dev/null || true ;;
      G018_SURFACE_PATH=*) eval "$line" 2>/dev/null || true ;;
      G018_SURFACE_AUTH=*) eval "$line" 2>/dev/null || true ;;
      G018_SURFACE_VIEWPORT=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G018_' "$ctx" 2>/dev/null || true)
}

should_run_018_cursor_agent() {
  if [[ "${AGENT_DESIGN_REVIEWER_ALWAYS:-0}" == "1" ]]; then
    [[ "${G018_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  fi
  [[ "${AGENT_018_SKIP_PREFLIGHT:-0}" == "1" ]] && {
    [[ "${G018_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${G018_OK:-0}" != "1" ]] && return 1
  [[ "${G018_SKIP_OPEN:-0}" == "1" ]] && return 1
  [[ "${G018_DAILY_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_design_reviewer() {
  echo "-----> design reviewer (018) <----"
  apply_agent_loop_mode
  if is_prod_ops_mode; then
    echo "----- design reviewer (018) (skip: prod-ops)"
    return 0
  fi
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/018-latest-context.txt"
  prepare_018_preflight_context "$ctx"
  echo "----- 018 preflight digest: $ctx (surface=${G018_SURFACE_ID:-?} path=${G018_SURFACE_PATH:-?} due=${G018_DAILY_DUE:-0})"
  if [[ "${G018_SKIP_OPEN:-0}" == "1" ]]; then
    echo "----- design reviewer (018) (skip: ${G018_OPEN_DESIGN_ISSUES:-?} open design-review issue(s))"
    echo "----- Override only with AGENT_018_ALLOW_WITH_OPEN=1"
    return 0
  fi
  if should_run_018_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- design reviewer (018) (skip: cursor-agent not on PATH)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- design reviewer (018) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 018: Read the preflight digest first (absolute path): $ctx
Then follow 018-design-reviewer.md. Today's surface is ${G018_SURFACE_ID} at ${G018_SURFACE_PATH} (auth=${G018_SURFACE_AUTH}, viewport=${G018_SURFACE_VIEWPORT}). Run front/scripts/test-design-review-surface.mjs with those env vars. File at most 2 design-review issues or stamp CLEAN. Do not create FEAT files. Stamp agents2/018-design-reviewer/time-of-last-review.txt. Do your job.$(idle_sweep_suffix)"
    run_agent "design reviewer (018)" \
      "true" \
      "018-design-reviewer.md" \
      "$msg" \
      "design-review"
  else
    if [[ "${G018_DAILY_DUE:-0}" != "1" ]]; then
      echo "----- design reviewer (018) (skip: daily not due; hours since stamp)"
    else
      echo "----- design reviewer (018) (skip: preflight not OK)"
    fi
    echo "----- Override: AGENT_DESIGN_REVIEWER_ALWAYS=1 or AGENT_018_SKIP_PREFLIGHT=1"
  fi
}

# G019_* set by scripts/code-scanning-fixer-preflight.sh
prepare_019_preflight_context() {
  local ctx="$1"
  G019_OK=0
  G019_OPEN_COUNT=0
  G019_SKIP_OPEN=0
  G019_DUE=0
  G019_ALERT_NUMBER=""
  G019_ALERT_RULE=""
  G019_ALERT_SEVERITY=""
  G019_ALERT_PATH=""
  if [[ ! -f "$CODE_SCANNING_FIXER_PREFLIGHT" ]]; then
    echo "G019 preflight script missing: $CODE_SCANNING_FIXER_PREFLIGHT" >"$ctx"
    return 0
  fi
  POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" \
    bash "$CODE_SCANNING_FIXER_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G019_OK=*) eval "$line" 2>/dev/null || true ;;
      G019_OPEN_COUNT=*) eval "$line" 2>/dev/null || true ;;
      G019_SKIP_OPEN=*) eval "$line" 2>/dev/null || true ;;
      G019_DUE=*) eval "$line" 2>/dev/null || true ;;
      G019_ALERT_NUMBER=*) eval "$line" 2>/dev/null || true ;;
      G019_ALERT_RULE=*) eval "$line" 2>/dev/null || true ;;
      G019_ALERT_SEVERITY=*) eval "$line" 2>/dev/null || true ;;
      G019_ALERT_PATH=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G019_' "$ctx" 2>/dev/null || true)
}

should_run_019_cursor_agent() {
  if [[ "${AGENT_CODE_SCANNING_FIXER_ALWAYS:-0}" == "1" ]]; then
    [[ "${G019_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  fi
  [[ "${AGENT_019_SKIP_PREFLIGHT:-0}" == "1" ]] && {
    [[ "${G019_SKIP_OPEN:-0}" == "1" ]] && return 1
    return 0
  }
  [[ "${G019_OK:-0}" != "1" ]] && return 1
  [[ "${G019_SKIP_OPEN:-0}" == "1" ]] && return 1
  [[ "${G019_DUE:-0}" != "1" ]] && return 1
  return 0
}

step_code_scanning_fixer() {
  echo "-----> code-scanning fixer (019) <----"
  apply_agent_loop_mode
  if is_prod_ops_mode; then
    echo "----- code-scanning fixer (019) (skip: prod-ops)"
    return 0
  fi
  if [[ "${AGENT_CODE_SCANNING_FIXER:-1}" == "0" ]]; then
    echo "----- code-scanning fixer (019) (skip: AGENT_CODE_SCANNING_FIXER=0)"
    return 0
  fi
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/019-latest-context.txt"
  prepare_019_preflight_context "$ctx"
  echo "----- 019 preflight digest: $ctx (open=${G019_OPEN_COUNT:-0} due=${G019_DUE:-0} alert=${G019_ALERT_NUMBER:-none} rule=${G019_ALERT_RULE:-})"
  if [[ "${G019_SKIP_OPEN:-0}" == "1" ]]; then
    echo "----- code-scanning fixer (019) (skip: open code-scanning issue or in-flight task)"
    echo "----- Override only with AGENT_019_ALLOW_WITH_OPEN=1"
    return 0
  fi
  if should_run_019_cursor_agent; then
    if ! have_cursor_agent; then
      echo "----- code-scanning fixer (019) (skip: cursor-agent not on PATH)" >&2
      return 0
    fi
    if ! sync_repo; then
      echo "----- code-scanning fixer (019) (skip: git sync failed)" >&2
      return 0
    fi
    local msg
    msg="Run 019: Read the preflight digest first (absolute path): $ctx
Then follow 019-code-scanning-fixer.md. Address ONLY alert #${G019_ALERT_NUMBER} (${G019_ALERT_RULE} / ${G019_ALERT_SEVERITY} at ${G019_ALERT_PATH}). Fix in-tree when clear, or dismiss false positives with reason, or open one code-scanning issue if too large. Cap one alert. Stamp agents2/019-code-scanning-fixer/time-of-last-review.txt. Do your job.$(idle_sweep_suffix)"
    run_agent "code-scanning fixer (019)" \
      "true" \
      "019-code-scanning-fixer.md" \
      "$msg" \
      "code-scanning"
  else
    if [[ "${G019_OPEN_COUNT:-0}" == "0" ]]; then
      echo "----- code-scanning fixer (019) (skip: no open Code Scanning alerts)"
    else
      echo "----- code-scanning fixer (019) (skip: not due / preflight not OK)"
    fi
    echo "----- Override: AGENT_CODE_SCANNING_FIXER_ALWAYS=1 or AGENT_019_SKIP_PREFLIGHT=1"
  fi
}

step_feat() {
  if ! any_root_task_glob 'FEAT-*.md'; then
    echo "----- feature coding (FEAT) (skip: no FEAT-*.md — no sync, no agent)"
    return 0
  fi
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/006-latest-context.txt"
  prepare_006_preflight_context "$ctx"
  echo "----- 006 preflight digest: $ctx"
  if ! should_run_006_cursor_agent; then
    echo "----- feature coding (FEAT) (skip: all FEAT tasks waiting for human — quiet until issue reply)"
    echo "----- Override: AGENT_FEAT_REVIEWER_ALWAYS=1 or AGENT_006_SKIP_PREFLIGHT=1"
    return 0
  fi
  if ! sync_repo; then
    echo "----- feature coding (FEAT) (skip: git sync failed)" >&2
    return 0
  fi
  echo "-----> feature coding (FEAT) <----"
  local msg
  msg="Run 010: Read the preflight digest first (absolute path): $ctx
Then follow 010-feature-coder.md — pick FEAT-*.md. If blocked waiting for human: post ONE waiting comment on the linked issue, add **Waiting notice posted:** <UTC ISO> to the task Status, then stop (no code). If **Waiting notice posted** is already set and preflight says SKIP, do not run gh comment again. Task conventions: TASKS-README.md. Do your job."
  run_agent "feature coding (FEAT)" \
    "true" \
    "010-feature-coder.md" \
    "$msg" \
    "feat"
}

# G006_* set by scripts/agent-feat-waiting-human-preflight.sh (sourced via eval of Summary lines).
prepare_006_preflight_context() {
  local ctx="$1"
  G006_FEAT_OK=0
  G006_FEAT_TOTAL=0
  G006_FEAT_ACTIONABLE=0
  G006_FEAT_WAITING_QUIET=0
  mkdir -p "$(dirname "$ctx")"
  if [[ ! -x "$FEAT_PREFLIGHT" ]]; then
    echo "G006 preflight script missing: $FEAT_PREFLIGHT" >"$ctx"
    G006_FEAT_OK=1
    G006_FEAT_ACTIONABLE=1
    return 0
  fi
  POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$FEAT_PREFLIGHT" "$ctx" || true
  local line
  while IFS= read -r line; do
    case "$line" in
      G006_FEAT_OK=*) eval "$line" 2>/dev/null || true ;;
      G006_FEAT_TOTAL=*) eval "$line" 2>/dev/null || true ;;
      G006_FEAT_ACTIONABLE=*) eval "$line" 2>/dev/null || true ;;
      G006_FEAT_WAITING_QUIET=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G006_' "$ctx" 2>/dev/null || true)
  if [[ "${G006_FEAT_TOTAL:-0}" -eq 0 ]]; then
    G006_FEAT_ACTIONABLE=1
  fi
}

should_run_006_cursor_agent() {
  [[ "${AGENT_FEAT_REVIEWER_ALWAYS:-0}" == "1" ]] && return 0
  [[ "${AGENT_006_SKIP_PREFLIGHT:-0}" == "1" ]] && return 0
  [[ "${G006_FEAT_OK:-0}" != "1" ]] && return 1
  (( G006_FEAT_ACTIONABLE > 0 ))
}

step_feature_coder_handoff() {
  if ! any_root_task_glob 'WIP-*.md'; then
    echo "----- feature coder handoff (012) (skip: no WIP-*.md — no sync, no agent)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- feature coder handoff (012) (skip: git sync failed)" >&2
    return 0
  fi
  echo "-----> feature coder handoff (012: WIP → UNTESTED check) <----"
  run_agent "feature coder handoff (012)" \
    "any_root_task_glob 'WIP-*.md'" \
    "012-feature-coder-handoff.md" \
    "Handoff pass: review WIP-*.md in agents2/tasks/; if implementation is complete per TASKS-README.md, rename to UNTESTED-*.md and apply gh labels as in the prompt. Do your job." \
    "handoff"
}

step_coder() {
  if ! any_root_task_glob 'NEW-*.md' 'WIP-*.md'; then
    echo "----- coding (skip: no NEW-*.md or WIP-*.md — no sync, no agent)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- coding (skip: git sync failed)" >&2
    return 0
  fi
  echo "-----> coding (NEW / WIP) <----"
  run_agent "coding" \
    "any_root_task_glob 'NEW-*.md' 'WIP-*.md'" \
    "002-coder/CODER.md" \
    "Start coding now. Prefer a NEW task if any (rename to WIP on start); otherwise continue an existing WIP to UNTESTED. Implement in this repo (back/, front/). Do your job." \
    "coding"
}

step_tester() {
  if ! any_root_task_glob 'UNTESTED-*.md' 'TESTING-*.md'; then
    echo "----- testing (skip: no UNTESTED-*.md or TESTING-*.md — no sync, no agent)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- testing (skip: git sync failed)" >&2
    return 0
  fi
  echo "-----> testing <----"
  run_agent "testing" \
    "any_root_task_glob 'UNTESTED-*.md' 'TESTING-*.md'" \
    "020-test.md" \
    "Start testing now. Prefer an UNTESTED task (rename to TESTING on start); if only TESTING-*.md remains, finish it — append Test report, then CLOSED (pass) or WIP (fail). Do your job." \
    "testing"
}

step_closing_review() {
  if ! any_root_task_glob 'CLOSED-*.md'; then
    echo "----- closing reviewer (skip: no CLOSED-*.md in tasks/ — no sync, no agent)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- closing reviewer (skip: git sync failed)" >&2
    return 0
  fi
  echo "-----> closing reviewer (CLOSED in tasks/) <----"
  run_agent "closing" \
    "any_root_task_glob 'CLOSED-*.md'" \
    "030-closing-reviewer.md" \
    "Start closing review now. Process CLOSED-*.md in agents2/tasks/; prepend summary; move to done/YYYY/MM/DD with scripts/move-agent-task-to-done.sh when done. Do your job." \
    "closing"
}

# Prune old wip/agent-host-autoshelve-* remotes (keep newest AGENT_AUTOSHELVE_KEEP, default 2).
step_autoshelve_prune() {
  if [[ "${AGENT_AUTOSHELVE_PRUNE:-1}" == "0" ]]; then
    echo "----- autoshelve prune (skip: AGENT_AUTOSHELVE_PRUNE=0)"
    return 0
  fi
  local script="${REPO_ROOT}/scripts/prune-agent-host-autoshelve-branches.sh"
  if [[ ! -f "$script" ]]; then
    echo "----- autoshelve prune (skip: missing ${script})" >&2
    return 0
  fi
  echo "-----> autoshelve prune <----"
  bash "$script" || echo "----- autoshelve prune: WARN non-zero exit" >&2
  return 0
}

# 009 — promote development → master on a daily cadence (shell only; no cursor-agent).
# Pushing master triggers Deploy to amvara9. See scripts/promote-development-to-master.sh.
step_daily_promote() {
  if [[ "${AGENT_PROMOTE:-1}" == "0" ]]; then
    echo "----- daily promote (009) (skip: AGENT_PROMOTE=0)"
    return 0
  fi
  local script="${REPO_ROOT}/scripts/promote-development-to-master.sh"
  if [[ ! -x "$script" && ! -f "$script" ]]; then
    echo "----- daily promote (009) (skip: missing ${script})" >&2
    return 0
  fi
  echo "-----> daily promote (009) <----"
  set +e
  bash "$script"
  local rc=$?
  set -e
  # 0 = promoted or already up to date; 2 = cadence skip / disabled — both OK for the loop
  if ((rc == 0 || rc == 2)); then
    return 0
  fi
  echo "----- daily promote (009) failed exit=${rc}" >&2
  return "$rc"
}

step_committer() {
  if ! has_pos_repo_uncommitted_changes; then
    echo "----- committer (changelog + commit) (skip: no uncommitted changes — no sync, no agent)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- committer (skip: git sync failed)" >&2
    return 0
  fi
  if ! has_pos_repo_uncommitted_changes; then
    echo "----- committer (skip after sync: working tree clean)"
    return 0
  fi
  echo "-----> committer (changelog + commit, POS repo) <----"

  local head_before=""
  head_before=$(cd "$REPO_ROOT" && git rev-parse HEAD 2>/dev/null) || head_before=""

  if [[ "${AGENT_COMMITTER_LOCAL:-1}" != "0" ]] && committer_try_local_stamp_only; then
    # Stamp/scan-only: leave dirty; do not commit or invoke cursor-agent (#313).
    return 0
  fi

  if [[ "${AGENT_COMMITTER_USE_CURSOR:-1}" != "1" ]] && [[ "${AGENT_COMMITTER_LOCAL:-1}" != "0" ]]; then
    echo "----- committer (skip cursor-agent: AGENT_COMMITTER_USE_CURSOR=0 — non-stamp changes need manual commit or set AGENT_COMMITTER_USE_CURSOR=1)"
    ( cd "$REPO_ROOT" && git status -sb ) || true
    return 0
  fi

  if ! have_cursor_agent; then
    echo "----- committer (skip: cursor-agent not on PATH — install cursor-agent or commit manually; then run scripts/link-commit-to-github-issues.sh)"
    return 0
  fi
  run_agent "committer (changelog + commit)" \
    "has_pos_repo_uncommitted_changes" \
    "040-committer.md" \
    "Run the 040-committer role on branch development. Review the diff: commit only when implementation looks complete and tests in task files are not failing. Write a clear, human-readable CHANGELOG.md [Unreleased] entry; bump front/package.json when warranted. Stage and commit all intended project files (not only changelog). Commit message: concise subject plus Refs #N for each related GitHub issue from agents2/tasks/*.md. Push origin development. After push, run ./scripts/link-commit-to-github-issues.sh if you did not already. Do not merge to master unless git-development-branch-workflow allows it." \
    "committer"
  committer_notify_github_issues_if_new_commit "$head_before"
}

# Run a cycle step; never abort the loop on a single step failure (set -e).
run_step() {
  local name="$1"
  shift
  set +e
  "$@"
  local rc=$?
  set -e
  if ((rc != 0)); then
    echo "----- step failed (continuing loop): ${name} exit=${rc}" >&2
  fi
  return 0
}

# Archive FEAT tasks waiting for human with no reply for AGENT_FEAT_WAITING_REJECT_DAYS (default 30).
step_feat_stale_reject() {
  if [[ "${AGENT_FEAT_STALE_REJECT:-1}" == "0" ]]; then
    echo "----- feat stale-reject (skip: AGENT_FEAT_STALE_REJECT=0)"
    return 0
  fi
  if [[ ! -x "$FEAT_STALE_REJECT" ]]; then
    echo "----- feat stale-reject (skip: missing $FEAT_STALE_REJECT)" >&2
    return 0
  fi
  # Only sync when a waiting FEAT exists (cheap glob); reject script is a no-op otherwise.
  shopt -s nullglob
  local waiting=()
  waiting=("$TASKDIR"/FEAT-*.md)
  shopt -u nullglob
  if ((${#waiting[@]} == 0)); then
    echo "----- feat stale-reject (skip: no FEAT-*.md)"
    return 0
  fi
  if ! sync_repo; then
    echo "----- feat stale-reject (skip: git sync failed)" >&2
    return 1
  fi
  echo "-----> feat stale-reject $(date "+%Y-%m-%d %H:%M:%S") <----"
  POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" bash "$FEAT_STALE_REJECT" || true
}

# G673_* set by scripts/idle-improvement-preflight.sh
prepare_673_preflight_context() {
  local ctx="$1"
  G673_OK=0
  G673_RUN=0
  G673_IDLE=0
  G673_PICK=""
  G673_REASON=""
  G673_QUEUE_BUSY=0
  G673_INTERVAL_WAIT=0
  if [[ ! -f "$IDLE_IMPROVE_PREFLIGHT" ]]; then
    echo "G673 preflight script missing: $IDLE_IMPROVE_PREFLIGHT" >"$ctx"
    return 0
  fi
  POS_REPO_ROOT="$REPO_ROOT" AGENT_GH_REPO="$GH_REPO" AGENT_LOOP_TMP="$AGENT_LOOP_TMP" \
    bash "$IDLE_IMPROVE_PREFLIGHT" "$ctx" || true
  while IFS= read -r line || [[ -n "$line" ]]; do
    case "$line" in
      G673_OK=*) eval "$line" 2>/dev/null || true ;;
      G673_RUN=*) eval "$line" 2>/dev/null || true ;;
      G673_IDLE=*) eval "$line" 2>/dev/null || true ;;
      G673_PICK=*) eval "$line" 2>/dev/null || true ;;
      G673_REASON=*) eval "$line" 2>/dev/null || true ;;
      G673_QUEUE_BUSY=*) eval "$line" 2>/dev/null || true ;;
      G673_INTERVAL_WAIT=*) eval "$line" 2>/dev/null || true ;;
    esac
  done < <(grep -E '^G673_' "$ctx" 2>/dev/null || true)
}

append_673_stamp() {
  local pick="$1" reason="$2"
  local stamp="${SCRIPTDIR}/021-idle-improvement/time-of-last-review.txt"
  mkdir -p "$(dirname "$stamp")"
  printf '%s | IDLE | pick=%s | reason=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$pick" "$reason" >>"$stamp"
}

# When the live queue is empty, wake ONE existing reviewer (008/014/015/016/018/019).
# Does not invent a parallel research agent. Disable: AGENT_IDLE_IMPROVE=0.
step_idle_improvement() {
  echo "-----> idle improvement (021) <----"
  apply_agent_loop_mode
  if is_prod_ops_mode; then
    echo "----- idle improvement (021) (skip: prod-ops)"
    return 0
  fi
  if [[ "${AGENT_IDLE_IMPROVE:-1}" == "0" ]]; then
    echo "----- idle improvement (021) (skip: AGENT_IDLE_IMPROVE=0)"
    return 0
  fi
  mkdir -p "$AGENT_LOOP_TMP"
  local ctx="${AGENT_LOOP_TMP}/021-latest-context.txt"
  prepare_673_preflight_context "$ctx"
  echo "----- 021 preflight digest: $ctx (run=${G673_RUN:-0} pick=${G673_PICK:-none} reason=${G673_REASON:-})"
  if [[ "${G673_RUN:-0}" != "1" || -z "${G673_PICK:-}" ]]; then
    echo "----- idle improvement (021) (skip: ${G673_REASON:-not idle})"
    return 0
  fi
  if ! have_cursor_agent; then
    echo "----- idle improvement (021) (skip: cursor-agent not on PATH)" >&2
    return 0
  fi
  echo "----- idle improvement (021): waking reviewer ${G673_PICK} (one sweep, existing caps/dedupe)"
  AGENT_IDLE_SWEEP=1
  export AGENT_IDLE_SWEEP
  case "${G673_PICK}" in
    008) AGENT_ENHANCEMENT_REVIEWER_ALWAYS=1 step_enhancement_reviewer ;;
    014) AGENT_CONSOLE_REVIEWER_ALWAYS=1 step_console_reviewer ;;
    015) AGENT_CODE_REVIEWER_ALWAYS=1 step_code_reviewer ;;
    016) AGENT_SECURITY_POLICE_ALWAYS=1 step_security_police ;;
    018) AGENT_DESIGN_REVIEWER_ALWAYS=1 step_design_reviewer ;;
    019) AGENT_CODE_SCANNING_FIXER_ALWAYS=1 step_code_scanning_fixer ;;
    *)
      echo "----- idle improvement (021) (skip: unknown pick ${G673_PICK})"
      unset AGENT_IDLE_SWEEP
      return 0
      ;;
  esac
  unset AGENT_IDLE_SWEEP
  append_673_stamp "${G673_PICK}" "ran"
}

run_full_cycle() {
  echo "$(date)"
  apply_agent_loop_mode
  if is_prod_ops_mode; then
    run_step "001 log reviewer (prod-ops)" step_log_reviewer
    return 0
  fi
  run_step "001 log reviewer" step_log_reviewer
  run_step "005 marketing repos" step_marketing_repos
  run_step "008 enhancement reviewer" step_enhancement_reviewer
  run_step "011 upstream monitor" step_upstream_monitor
  run_step "013 weekly blog" step_weekly_blog
  run_step "014 console reviewer" step_console_reviewer
  run_step "015 code reviewer" step_code_reviewer
  run_step "016 security police" step_security_police
  run_step "017 dependabot steward" step_dependabot_steward
  run_step "018 design reviewer" step_design_reviewer
  run_step "019 code-scanning fixer" step_code_scanning_fixer
  run_step "006b feat stale-reject" step_feat_stale_reject
  local i=0
  local has_feat has_actionable_feat
  while (( i < 5 )); do
    has_feat=false
    has_actionable_feat=false
    shopt -s nullglob
    for _ in "$TASKDIR"/FEAT-*.md; do has_feat=true; break; done
    shopt -u nullglob
    if ! $has_feat; then
      if (( i == 0 )); then
        echo "----- feature coding (FEAT): queue empty, skipping up to 5 batch slots (saves git sync)"
      fi
      break
    fi
    prepare_006_preflight_context "${AGENT_LOOP_TMP}/006-latest-context.txt"
    if should_run_006_cursor_agent; then
      has_actionable_feat=true
    fi
    if ! $has_actionable_feat; then
      if (( i == 0 )); then
        echo "----- feature coding (FEAT): queue parked waiting for human — skipping batch (see ${AGENT_LOOP_TMP}/006-latest-context.txt)"
      fi
      break
    fi
    # Prevent mid-batch autoshelve thrash: commit (or stop FEAT) when dirt is high.
    if ! feat_dirt_gate_ok; then
      break
    fi
    run_step "006 feature coder ($((i + 1))/5)" step_feat
    # Commit after each FEAT so the next sync_repo cannot shelve a stacked dirty tree.
    if [[ "${AGENT_FEAT_COMMIT_AFTER:-1}" != "0" ]] && has_pos_repo_uncommitted_changes; then
      echo "----- feature coding (FEAT): post-FEAT committer (AGENT_FEAT_COMMIT_AFTER=1)" >&2
      run_step "007 committer (after FEAT $((i + 1)))" step_committer
    fi
    ((i++)) || true
  done
  run_step "002 coder" step_coder
  run_step "012 feature-coder handoff" step_feature_coder_handoff
  run_step "003 tester" step_tester
  run_step "004 closing reviewer" step_closing_review
  run_step "021 idle improvement" step_idle_improvement
  run_step "007 committer" step_committer
  run_step "autoshelve prune" step_autoshelve_prune
  run_step "009 daily promote" step_daily_promote
}

usage() {
  cat >&2 <<EOF
Usage: $(basename "$0") [COMMAND]

  (no args)       Run full agent cycle every ${AGENT_LOOP_SLEEP_MINUTES:-5} minutes (loop; sleep is minute-based via conversion to seconds).

  Single run:
    log, log-reviewer, 001   Log / incident reviewer (001; runs first in full cycle)
    marketing, mkt, 005      Marketing repos reviewer (NNN_slug org repos → deploy / FEAT-MKT)
    enhancement, enhance, 008  Enhancement reviewer (weekly docs/demo/queue sweep → FEAT-0 / NEW-0)
    upstream, 011            Upstream monitor (URY, FloCafe, OrderRestro, TastyIgniter → POS issues)
    blog, weekly-blog, 013   Weekly CHANGELOG digest → front/public/news/ (or needs-human ask)
    console, console-review, 014  Weekly browser console scan → console-error issues (skip if any open)
    code-review, code, 015   Weekly senior code review → code-review issues (skip if any open)
    security-police, security, 016  Weekly security police → security-police issues (skip if any open)
    dependabot, dependabot-steward, 017  Dependabot PR steward (rebase + one safe merge/cycle + optional cursor; no issues)
    design-review, design, 018  Daily rotating design review → design-review issues (skip if any open)
    code-scanning, codeql, 019  One Code Scanning alert per cycle (fix / dismiss / track)
    idle, idle-improve, 021  Idle improvement: wake one existing reviewer when the queue is empty
    feat, feature   Feature coder (FEAT-*.md in agents2/tasks/)
    feat-stale-reject, stale-reject, 006b  Reject waiting FEATs with no human reply ≥ AGENT_FEAT_WAITING_REJECT_DAYS
    coder           Coder (NEW-*.md or WIP-*.md; prompt agents2/002-coder/CODER.md)
    handoff, 012    Feature-coder handoff (WIP-*.md → verify complete → UNTESTED-*.md)
    tester          Tester (UNTESTED-*.md or in-progress TESTING-*.md)
    closing-review  Closing reviewer (CLOSED-*.md still in agents2/tasks/)
    committer       Changelog + commit when POS repo has local changes
    promote, 009, deploy  Daily promote development → master (shell; triggers Deploy to amvara9)

    help, -h, --help   Show this help

Environment:
  AGENT_LOOP_MODE            full (default) or prod-ops. prod-ops = Docker log preflight + severe-log GitHub alert only; forces AGENT_GIT_SYNC=0 and AGENT_PROMOTE=0 (use on amvara9).
  AGENT_LOOP_SLEEP_MINUTES   Sleep between full cycles when looping (default: 5).
  AGENT_PROMOTE              If 0, skip 009 daily promote (default: 1).
  AGENT_PROMOTE_INTERVAL_HOURS  Min hours since last master tip before promote (default: 24).
  AGENT_PROMOTE_WINDOW       If not 0 (default 1), routine promote only in night window (default 02:00-05:00 Europe/Madrid).
  AGENT_PROMOTE_WINDOW_START / END / TZ  Night window bounds (HH:MM end exclusive; TZ IANA name).
  AGENT_PROMOTE_FORCE=1      Human ship-now: bypass cadence and night window (still no-ops if already up to date).
  AGENT_PROMOTE_SECURITY_FORCE  If not 0 (default 1), skip 24h cadence for CLOSED security / production-urgent issues; night window still applies.
  AGENT_AUTOSHELVE_PRUNE     If 0, skip pruning wip/agent-host-autoshelve-* remotes (default: 1).
  AGENT_AUTOSHELVE_KEEP      Keep newest N autoshelve remotes (default: 2; 0 = delete all matching after merge review).
  AGENT_AUTOSHELVE_PRUNE_DRY_RUN  If 1, list deletes only.
  AGENT_GIT_SYNC             If 0, skip git fetch/pull before each step (default: 1).
  AGENT_LOOP_TMP             Directory for 001 preflight digest (default: \$TMPDIR/pos-agent-loop).
  AGENT_GH_REPO              Repo for gh issue list and security-advisories API (default: satisfecho/pos).
  AGENT_LOG_REVIEWER_ALWAYS  If 1, always invoke 001 cursor-agent (skip preflight gate).
  AGENT_001_SKIP_PREFLIGHT   If 1, always invoke 001 (legacy); digest still written when built.
  AGENT_001_RUN_WHEN_GH_UNKNOWN  If 1, run 001 when gh failed/missing and digest otherwise empty.
  AGENT_COMMITTER_LOCAL        If not 0 (default 1), when the dirty tree is only allowlisted stamp/scan files (001/005/008/011/013/014/015/016/017 time-of-last-review / last-scan.json / last-actions.json), skip commit and cursor-agent (leave stamps local). Set to 0 to fall through (not recommended for stamp-only).
  AGENT_COMMITTER_USE_CURSOR   If 1 (default), run 040-committer via cursor-agent when there are non-stamp changes. Set to 0 to disable cursor committer (manual commits only).
  AGENT_001_LOCAL_LOG_REVIEWER  If not 0 (default 1), never invoke cursor-agent for 001 when only non-severe Docker log heuristics fired and GitHub preflight succeeded with zero untracked issues and zero untracked security advisories (fully local digest + optional Ollama triage). Standing ASGI / Internal Server hits set G001_SEVERE_LOG_SIGNALS=1 and always bypass this skip (#477). Set to 0 to allow cursor-agent for ordinary log-only noise too.
  AGENT_001_SEVERE_LOG_ESCALATE  If not 0 (default 1), when G001_SEVERE_LOG_SIGNALS=1 run scripts/agent-001-escalate-severe-logs.sh to open a deduped tracking GitHub issue (no raw log blobs). Set to 0 to skip deterministic create (cursor-agent still runs for severe).
  AGENT_001_LOG_LOOKBACK_MAX_HOURS  Cap docker logs --since for 001 heuristics (default 24). Older stamp ISOs are clamped so stale ASGI lines cannot re-fire forever (#492).
  AGENT_001_SEVERE_COOLDOWN_HOURS  After a matching severe fingerprint issue is closed, do not re-open for this many hours (default 48; 0 disables). See escalate script (#492).
  AGENT_LOOP_SELF_REEXEC  If not 0 (default 1), the infinite loop re-execs when pos-cursor-loop.sh changes on disk so lookback/cooldown fixes load without a manual restart (#509).
  AGENT_001_OLLAMA_LOG_TRIAGE  If 0, never run local LLM triage. Otherwise (default) triage runs when llama.cpp OpenAI API responds (GET \$LLAMA_CPP_BASE_URL/models, default http://127.0.0.1:8080/v1) and python3 exists, or when ollama list shows ≥1 model at OLLAMA_HOST (default http://127.0.0.1:11434) — only for log-only 001 signals. Severe ASGI/Internal Server is never cleared by local triage. LLAMA_CPP_MODEL (default Bonsai-8B.gguf); OLLAMA_MODEL (default Gemma4:latest). Default triage order is Ollama first, then llama.cpp; AGENT_001_LLAMA_CPP_FIRST=1 restores llama-first. AGENT_001_SKIP_LLAMA_CPP=1 forces Ollama only.   AGENT_001_LOG_TRIAGE_DEBUG=1 prints triage script stderr (llama.cpp / ollama errors).
  AGENT_MARKETING_REVIEWER_ALWAYS  If 1, always invoke 005 cursor-agent.
  AGENT_005_SKIP_PREFLIGHT         If 1, always invoke 005 (legacy always-run).
  AGENT_CURSOR_MODEL               Model id for cursor-agent (default: auto).
  AGENT_CURSOR_TIMEOUT             If 0, no wall-clock limit on cursor-agent (default: on).
  AGENT_CURSOR_TIMEOUT_MINUTES     Default max minutes per step (default: 25).
  AGENT_TESTER_TIMEOUT_MINUTES     Tester step limit (default: 32; deploy poll + prod checks).
  AGENT_FEAT_TIMEOUT_MINUTES       Feature coder limit (default: same as AGENT_CURSOR_TIMEOUT_MINUTES).
  AGENT_CODER_TIMEOUT_MINUTES      Main coder limit (default: same as AGENT_CURSOR_TIMEOUT_MINUTES).
  AGENT_REVIEWER_TIMEOUT_MINUTES   001 / 005 / 008 / 011 / 013 / 014 / 015 / 016 / 017 / 018 / 019 limit (default: same as AGENT_CURSOR_TIMEOUT_MINUTES).
  AGENT_DEPENDABOT_STEWARD         If 0, skip 017 entirely (default: 1).
  AGENT_DEPENDABOT_STEWARD_ALWAYS  If 1, always invoke 017 cursor-agent when open Dependabot PRs exist.
  AGENT_017_SKIP_PREFLIGHT         If 1, always invoke 017 cursor (after local steward).
  AGENT_017_CURSOR                 If 0, local steward only (rebase + merge); never cursor-agent (default: 1).
  AGENT_017_AUTO_MERGE             If 0, skip the one-per-cycle safe squash-merge (default: 1).
  AGENT_017_REBASE_COOLDOWN_HOURS  Min hours between @dependabot rebase on the same PR (default: 24).
  AGENT_017_CURSOR_INTERVAL_HOURS  Min hours between optional failed-CI cursor passes (default: 24).
  AGENT_017_CURSOR_ON_FAILED_CI    If 1, also wake 017 cursor about daily when Dependabot CI is red (default: 0; stuck conflicts still wake cursor).
  AGENT_DESIGN_REVIEWER_ALWAYS     If 1, always invoke 018 cursor-agent (still skips when open design-review issues).
  AGENT_018_SKIP_PREFLIGHT         If 1, always invoke 018 (legacy always-run; still respects open-issue skip).
  AGENT_018_ALLOW_WITH_OPEN        If 1, allow 018 even when open design-review issues exist.
  AGENT_IDLE_IMPROVE               If 0, skip 021 idle improvement (default: 1).
  AGENT_IDLE_IMPROVE_INTERVAL_HOURS  Min hours between idle sweeps (default: 6).
  AGENT_IDLE_REVIEWER_MIN_HOURS    Min hours since a candidate reviewer's stamp (default: 24).
  AGENT_IDLE_SKIP_RECENT_MINUTES   Skip idle if a candidate stamped this recently (default: 30).
  AGENT_CODE_SCANNING_FIXER        If 0, skip 019 entirely (default: 1).
  AGENT_CODE_SCANNING_FIXER_ALWAYS If 1, always invoke 019 when open alerts exist (still respects open-issue skip).
  AGENT_019_SKIP_PREFLIGHT         If 1, always invoke 019 (still respects open-issue skip).
  AGENT_019_ALLOW_WITH_OPEN        If 1, allow 019 even when open code-scanning issues / tasks exist.
  AGENT_UPSTREAM_MONITOR_ALWAYS  If 1, always invoke 011 cursor-agent.
  AGENT_011_SKIP_PREFLIGHT         If 1, always invoke 011 (legacy always-run).
  AGENT_WEEKLY_BLOG_ALWAYS         If 1, always invoke 013 cursor-agent.
  AGENT_013_SKIP_PREFLIGHT         If 1, always invoke 013 (legacy always-run).
  AGENT_CODE_REVIEWER_ALWAYS       If 1, always invoke 015 cursor-agent (still skips when open code-review issues).
  AGENT_015_SKIP_PREFLIGHT         If 1, always invoke 015 (legacy always-run; still respects open-issue skip).
  AGENT_015_ALLOW_WITH_OPEN        If 1, allow 015 even when open code-review issues exist.
  AGENT_015_LOOKBACK_DAYS          Commits listed in 015 digest (default 7).
  AGENT_SECURITY_POLICE_ALWAYS     If 1, always invoke 016 cursor-agent (still skips when open security-police issues).
  AGENT_016_SKIP_PREFLIGHT         If 1, always invoke 016 (legacy always-run; still respects open-issue skip).
  AGENT_016_ALLOW_WITH_OPEN        If 1, allow 016 even when open security-police issues exist.
  AGENT_016_LOOKBACK_DAYS          Commits listed in 016 digest (default 7).
  UPSTREAM_WATCH_INTERVAL_DAYS     Days between GitHub scans (default: 7, from config/upstream-watch.json).
  UPSTREAM_WATCH_FORCE             If 1, preflight scans GitHub even when the interval has not elapsed.
  AGENT_ENHANCEMENT_REVIEWER_ALWAYS  If 1, always invoke 008 cursor-agent.
  AGENT_008_SKIP_PREFLIGHT         If 1, always invoke 008 (legacy always-run).
  AGENT_FEAT_REVIEWER_ALWAYS       If 1, always invoke 006 feature coder (skip waiting-human preflight).
  AGENT_006_SKIP_PREFLIGHT         If 1, same as AGENT_FEAT_REVIEWER_ALWAYS for 006 (legacy always-run).
  AGENT_FEAT_STALE_REJECT          If 0, skip auto-reject of waiting FEATs (default: 1).
  AGENT_FEAT_WAITING_REJECT_DAYS   Days after Waiting notice with no human reply before REJECTED (default: 30).
  AGENT_FEAT_STALE_CLOSE_ISSUE     If 0, leave GitHub issue open when auto-rejecting (default: 1 closes as not planned).
  On timeout the loop continues (exit 124); TESTING-/WIP- tasks are retried on the next cycle.

Docker / app stack: start separately from repo root with ./run.sh -dev

Git: FEAT/NEW-WIP/tester/closing/committer run scripts/git-sync-development.sh only when that step has work (queue or uncommitted changes). 001 syncs when its gate opens.

Prompt files in this directory (agents2/): 001-gh-reviewer.md, 005-marketing-repos-reviewer.md, 008-enhancement-reviewer.md, 011-upstream-monitor.md, 013-weekly-blog.md, 014-console-reviewer.md, 015-code-reviewer.md, 016-security-police.md, 017-dependabot-steward.md, 018-design-reviewer.md, 019-code-scanning-fixer.md, 010-feature-coder.md, 012-feature-coder-handoff.md (runs after coder when WIP-*.md exists), 020-test.md, 030-closing-reviewer.md, 040-committer.md; idle sweep 021 reuses those reviewers (no separate research prompt). Task naming: TASKS-README.md. Main coder (NEW/WIP): 002-coder/CODER.md. See docs/agent-loop.md.
EOF
}

if [[ -n "${1:-}" ]]; then
  case "$1" in
    help | -h | --help)
      usage
      exit 0
      ;;
    log | log-reviewer | 001) step_log_reviewer ;;
    marketing | mkt | 005) step_marketing_repos ;;
    enhancement | enhance | 008) step_enhancement_reviewer ;;
    upstream | 011) step_upstream_monitor ;;
    blog | weekly-blog | 013) step_weekly_blog ;;
    console | console-review | 014) step_console_reviewer ;;
    code-review | code | 015) step_code_reviewer ;;
    security-police | security | 016) step_security_police ;;
    dependabot | dependabot-steward | 017) step_dependabot_steward ;;
    design-review | design | 018) step_design_reviewer ;;
    code-scanning | codeql | 019) step_code_scanning_fixer ;;
    idle | idle-improve | 021) step_idle_improvement ;;
    feat | feature) step_feat ;;
    feat-stale-reject | stale-reject | 006b) step_feat_stale_reject ;;
    coder) step_coder ;;
    handoff | 012 | feature-handoff) step_feature_coder_handoff ;;
    tester) step_tester ;;
    closing-review | closing-closed) step_closing_review ;;
    committer) step_committer ;;
    promote | 009 | deploy) step_daily_promote ;;
    *)
      usage
      exit 1
      ;;
  esac
  exit 0
fi

apply_agent_loop_mode
if ! is_prod_ops_mode && ! have_cursor_agent; then
  echo "cursor-agent not found on PATH. Install Cursor CLI or add to PATH." >&2
  echo "Loop aborted. Single commands will no-op until cursor-agent is available." >&2
  exit 1
fi
if is_prod_ops_mode; then
  echo "----- starting prod-ops loop (logs + alert; AGENT_GIT_SYNC=0 AGENT_PROMOTE=0)"
fi

# Local wall-clock when the current sleep ends (GNU date first, then BSD/macOS).
next_cycle_eta_local() {
  local end_epoch=$(( $(date +%s) + sleepseconds ))
  local fmt='+%Y-%m-%d %H:%M:%S %z'
  date -d "@$end_epoch" "$fmt" 2>/dev/null || date -r "$end_epoch" "$fmt" 2>/dev/null || echo "epoch ${end_epoch}"
}

# Fingerprint of this orchestrator script (inode/size/mtime). Long-running
# `while true` loads functions once; without re-exec, lookback/cooldown fixes
# on disk stay dead until a manual restart (#509 after #491/#492).
loop_script_fingerprint() {
  local path="${1:-$0}"
  # Prefer the real path when $0 is relative or via the agents/ symlink.
  if command -v readlink >/dev/null 2>&1; then
    path="$(readlink -f "$path" 2>/dev/null || printf '%s' "$path")"
  fi
  # GNU stat first; BSD/macOS fallback. Empty string = skip re-exec checks.
  stat -c '%i:%s:%Y' "$path" 2>/dev/null \
    || stat -f '%i:%z:%m' "$path" 2>/dev/null \
    || true
}

# If agents2/pos-cursor-loop.sh changed on disk since this process started,
# replace ourselves so the next cycle runs the new lookback/cooldown code.
maybe_reexec_loop_script() {
  [[ "${AGENT_LOOP_SELF_REEXEC:-1}" == "0" ]] && return 0
  local now_fp
  now_fp="$(loop_script_fingerprint "$0")"
  [[ -n "$now_fp" ]] || return 0
  if [[ -z "${_AGENT_LOOP_SCRIPT_FP:-}" ]]; then
    _AGENT_LOOP_SCRIPT_FP="$now_fp"
    return 0
  fi
  if [[ "$now_fp" == "$_AGENT_LOOP_SCRIPT_FP" ]]; then
    return 0
  fi
  echo "----- pos-cursor-loop.sh changed on disk (fp ${_AGENT_LOOP_SCRIPT_FP} -> ${now_fp}); re-exec to load lookback/cooldown guards (#509)"
  # Preserve argv; cd back to SCRIPTDIR happens at top of the new process.
  cd "$REPO_ROOT" || true
  exec bash "$0" "$@"
}

_AGENT_LOOP_SCRIPT_FP="$(loop_script_fingerprint "$0")"

while true; do
  maybe_reexec_loop_script "$@"
  set +e
  run_full_cycle
  local_cycle_rc=$?
  set -e
  if ((local_cycle_rc != 0)); then
    echo "----- full cycle error (continuing): exit=${local_cycle_rc}" >&2
  fi
  echo "----- sleeping ${sleepminutes}m (${sleepseconds}s); next cycle ~ $(next_cycle_eta_local)"
  sleep "$sleepseconds"
done
