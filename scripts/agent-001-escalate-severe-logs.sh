#!/usr/bin/env bash
# Deterministic escalate for standing ASGI / Internal Server Docker log hits.
# Called from agents2/pos-cursor-loop.sh when G001_SEVERE_LOG_SIGNALS=1 so production
# 500s are not silently dropped by AGENT_001_LOCAL_LOG_REVIEWER.
#
# Usage: scripts/agent-001-escalate-severe-logs.sh /path/to/001-latest-context.txt
# Env:
#   AGENT_GH_REPO                     Default satisfecho/pos
#   AGENT_001_SEVERE_LOG_ESCALATE     If 0, no-op exit 0 (caller may still invoke cursor-agent)
#   AGENT_001_SEVERE_COOLDOWN_HOURS   After a matching fingerprint issue is closed, skip
#                                     re-create for this many hours (default 48; 0 = off).
#                                     Prevents false re-file when Docker still holds a fixed
#                                     Exception in ASGI line (#492 after #491).
#
# Exit: 0 always (non-fatal for the loop). Prints ISSUE_CREATED=<n>, ISSUE_EXISTS=<n>,
# ISSUE_COOLDOWN=<n>, or SKIP=...
# Does not paste raw Docker log blobs (may contain PII) into the issue body.

set -euo pipefail

ctx="${1:?usage: $0 /path/to/001-latest-context.txt}"
GH_REPO="${AGENT_GH_REPO:-satisfecho/pos}"

if [[ "${AGENT_001_SEVERE_LOG_ESCALATE:-1}" == "0" ]]; then
  echo "SKIP=escalate-disabled"
  exit 0
fi

if [[ ! -f "$ctx" ]]; then
  echo "SKIP=missing-context" >&2
  exit 0
fi

if ! command -v gh >/dev/null 2>&1; then
  echo "SKIP=gh-missing" >&2
  exit 0
fi

# Only the standing server-error class (not TS/NG/scanner 404 noise).
severe_section=$(sed -n '/=== Docker log incident/,/=== Preflight summary ===/p' "$ctx" || true)
if ! printf '%s\n' "$severe_section" | grep -qiE 'Exception in ASGI|Internal Server'; then
  echo "SKIP=no-severe-pattern"
  exit 0
fi

classes=()
printf '%s\n' "$severe_section" | grep -qi 'Exception in ASGI' && classes+=("asgi-exception")
printf '%s\n' "$severe_section" | grep -qi 'Internal Server' && classes+=("internal-server")

if ((${#classes[@]} == 0)); then
  echo "SKIP=no-severe-class"
  exit 0
fi

# Stable fingerprint from sorted class tags (no raw log text).
IFS=$'\n' sorted=($(printf '%s\n' "${classes[@]}" | sort -u))
unset IFS
fingerprint=$(IFS=+; echo "${sorted[*]}")

containers=()
for c in pos-back pos-front pos-haproxy pos-postgres; do
  if printf '%s\n' "$severe_section" | awk -v c="$c" '
    $0 ~ "^--- " c " " {p=1; next}
    $0 ~ /^--- / {p=0}
    p && /Exception in ASGI|Internal Server/ {found=1}
    END { exit found ? 0 : 1 }
  '; then
    containers+=("$c")
  fi
done
container_list="unknown"
if ((${#containers[@]} > 0)); then
  container_list=$(IFS=,; echo "${containers[*]}")
fi

host_short=$(hostname -s 2>/dev/null || hostname 2>/dev/null || echo unknown)
utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# fingerprint is only from our class tags (asgi-exception / internal-server); safe to embed.
existing="$(
  gh issue list --repo "$GH_REPO" --state open --limit 40 \
    --json number,body \
    --jq ".[] | select((.body // \"\") | contains(\"agent-log-incident: severe\")) | select((.body // \"\") | contains(\"fingerprint: ${fingerprint}\")) | .number" \
  2>/dev/null | head -1 || true
)"
if [[ -n "${existing:-}" ]]; then
  echo "ISSUE_EXISTS=${existing}"
  {
    echo ""
    echo "=== 001 severe log escalate (deterministic) ==="
    echo "Open issue already exists #${existing} for fingerprint=${fingerprint}"
  } >>"$ctx"
  exit 0
fi

# Cooldown: do not re-open the same fingerprint immediately after close (#492).
cooldown_h="${AGENT_001_SEVERE_COOLDOWN_HOURS:-48}"
if [[ "$cooldown_h" =~ ^[0-9]+$ ]] && (( cooldown_h > 0 )); then
  cooldown_cutoff=$(date -u -d "${cooldown_h} hours ago" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
    || date -u -v-"${cooldown_h}"H +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
    || true)
  if [[ -n "${cooldown_cutoff:-}" ]]; then
    recent_closed="$(
      gh issue list --repo "$GH_REPO" --state closed --limit 40 \
        --json number,body,closedAt \
        --jq ".[]
          | select((.body // \"\") | contains(\"agent-log-incident: severe\"))
          | select((.body // \"\") | contains(\"fingerprint: ${fingerprint}\"))
          | select((.closedAt // \"\") >= \"${cooldown_cutoff}\")
          | .number" \
        2>/dev/null | head -1 || true
    )"
    if [[ -n "${recent_closed:-}" ]]; then
      echo "ISSUE_COOLDOWN=${recent_closed}"
      {
        echo ""
        echo "=== 001 severe log escalate (deterministic) ==="
        echo "Cooldown: closed #${recent_closed} for fingerprint=${fingerprint} within ${cooldown_h}h; skip re-create"
      } >>"$ctx"
      exit 0
    fi
  fi
fi

title="Production log incident: ${fingerprint} (${container_list})"
body="$(cat <<EOF
agent-log-incident: severe
fingerprint: ${fingerprint}

## Problem / goal
Standing Docker log heuristics matched **ASGI / Internal Server** patterns on the agent host. The local log reviewer path must not silently skip these.

- **Fingerprint:** \`${fingerprint}\`
- **Containers (heuristic):** ${container_list}
- **Host (short):** \`${host_short}\`
- **Detected (UTC):** ${utc}
- **Digest path (host):** \`${ctx}\`

## Notes for agents
- Do **not** paste raw production log blobs or PII into task files or commits.
- Investigate the matching container logs for \`Exception in ASGI\` / \`Internal Server\`, fix on **development**, and add a regression test when feasible.
- Related gap doc: \`docs/0099-prod-log-review-gap-password-reset.md\` (#477).
EOF
)"

url=""
if url=$(gh issue create --repo "$GH_REPO" \
  --title "$title" \
  --label "bug" \
  --body "$body" 2>/dev/null); then
  num=$(printf '%s\n' "$url" | grep -oE '[0-9]+$' || true)
  echo "ISSUE_CREATED=${num:-unknown}"
  {
    echo ""
    echo "=== 001 severe log escalate (deterministic) ==="
    echo "Opened tracking issue: ${url}"
    echo "fingerprint=${fingerprint} containers=${container_list}"
  } >>"$ctx"
else
  echo "SKIP=gh-create-failed" >&2
  {
    echo ""
    echo "=== 001 severe log escalate (deterministic) ==="
    echo "gh issue create failed for fingerprint=${fingerprint}"
  } >>"$ctx"
fi
