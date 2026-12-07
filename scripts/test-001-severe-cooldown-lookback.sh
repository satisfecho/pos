#!/usr/bin/env bash
# Regression: 001 lookback max-hours clamp + severe escalate closed-fingerprint cooldown (#492).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# --- lookback clamp (mirror pos-cursor-loop.sh logic; no Docker required) ---
clamp_lookback() {
  local last_iso="$1"
  local max_h="$2"
  local now_iso="$3"
  local cutoff
  # Derive cutoff from a fixed "now" so the test is deterministic.
  # now_iso - max_h hours via GNU date relative to that instant.
  cutoff=$(date -u -d "${now_iso} ${max_h} hours ago" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
    || date -u -j -f '%Y-%m-%dT%H:%M:%SZ' -v-"${max_h}"H "$now_iso" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null \
    || true)
  [[ -n "$cutoff" ]] || { echo "FAIL: could not compute cutoff" >&2; return 1; }
  if [[ -n "$last_iso" ]] && [[ "$last_iso" < "$cutoff" ]]; then
    printf '%s\n' "$cutoff"
  else
    printf '%s\n' "$last_iso"
  fi
}

now="2026-12-03T17:30:00Z"
# Stamp older than 24h must clamp.
got=$(clamp_lookback "2026-10-03T19:45:15Z" 24 "$now")
want="2026-12-02T17:30:00Z"
if [[ "$got" != "$want" ]]; then
  echo "FAIL: lookback clamp expected $want, got '$got'" >&2
  exit 1
fi
# Recent stamp must stay unchanged.
got=$(clamp_lookback "2026-12-03T16:00:00Z" 24 "$now")
want="2026-12-03T16:00:00Z"
if [[ "$got" != "$want" ]]; then
  echo "FAIL: recent stamp should not clamp; got '$got'" >&2
  exit 1
fi

# --- escalate script: SKIP paths + cooldown jq shape (fixture digest, no gh create) ---
TMP="${TMPDIR:-/tmp}/pos-test-001-severe-$$"
mkdir -p "$TMP"
trap 'rm -rf "$TMP"' EXIT

ctx_noise="$TMP/noise.txt"
cat >"$ctx_noise" <<'EOF'
=== Docker log incident heuristics (pos-front, pos-back, pos-haproxy, pos-postgres) ===

--- pos-back (--since 2026-12-03T16:00:00Z) ---
Traceback (most recent call last):
AttributeError: 'Settings' object has no attribute 'db_pool_size'

=== Preflight summary ===
G001_SEVERE_LOG_SIGNALS=0
EOF

out=$(AGENT_001_SEVERE_LOG_ESCALATE=1 "$ROOT/scripts/agent-001-escalate-severe-logs.sh" "$ctx_noise")
if [[ "$out" != "SKIP=no-severe-pattern" ]]; then
  echo "FAIL: Traceback-only digest must SKIP=no-severe-pattern, got '$out'" >&2
  exit 1
fi

ctx_severe="$TMP/severe.txt"
cat >"$ctx_severe" <<'EOF'
=== Docker log incident heuristics (pos-front, pos-back, pos-haproxy, pos-postgres) ===

--- pos-back (--since 2026-12-03T16:00:00Z) ---
Exception in ASGI application

=== Preflight summary ===
G001_SEVERE_LOG_SIGNALS=1
EOF

# Cooldown jq: closedAt within window matches; older closedAt does not.
cooldown_cutoff="2026-12-01T17:30:00Z"
fp="asgi-exception"
jq_ok=$(jq -n \
  --arg fp "$fp" \
  --argjson family 1 \
  --arg cut "$cooldown_cutoff" \
  '[
    {"number":491,"body":"agent-log-incident: severe\nfingerprint: asgi-exception\n","closedAt":"2026-12-03T17:23:00Z"},
    {"number":400,"body":"agent-log-incident: severe\nfingerprint: asgi-exception\n","closedAt":"2026-11-01T10:00:00Z"}
  ]
  | map(select((.body // "") | contains("agent-log-incident: severe"))
      | select(
          if $family == 1 then
            ((.body // "") | contains("fingerprint: asgi-exception"))
            or ((.body // "") | contains("fingerprint: internal-server"))
          else
            ((.body // "") | contains("fingerprint: " + $fp))
          end
        )
      | select((.closedAt // "") >= $cut)
      | .number)
  | .[0]' )
if [[ "$jq_ok" != "491" ]]; then
  echo "FAIL: cooldown jq should pick #491, got '$jq_ok'" >&2
  exit 1
fi

# Related ASGI/ISE family (#518): closed asgi-exception must cooldown sibling
# asgi-exception+internal-server (exact-string match alone would miss this).
family_ok=$(jq -n \
  --arg fp "asgi-exception+internal-server" \
  --argjson family 1 \
  --arg cut "2026-12-05T18:00:00Z" \
  '[
    {"number":509,"body":"agent-log-incident: severe\nfingerprint: asgi-exception\n","closedAt":"2026-12-05T18:00:15Z"},
    {"number":486,"body":"agent-log-incident: severe\nfingerprint: asgi-exception+internal-server\n","closedAt":"2026-12-01T10:00:00Z"}
  ]
  | map(select((.body // "") | contains("agent-log-incident: severe"))
      | select(
          if $family == 1 then
            ((.body // "") | contains("fingerprint: asgi-exception"))
            or ((.body // "") | contains("fingerprint: internal-server"))
          else
            ((.body // "") | contains("fingerprint: " + $fp))
          end
        )
      | select((.closedAt // "") >= $cut)
      | .number)
  | .[0]' )
if [[ "$family_ok" != "509" ]]; then
  echo "FAIL: related ASGI family cooldown should pick #509 for sibling fingerprint, got '$family_ok'" >&2
  exit 1
fi

# Exact-only match must NOT pick #509 for the combined fingerprint (documents the #518 gap).
exact_miss=$(jq -nr \
  --arg fp "asgi-exception+internal-server" \
  --arg cut "2026-12-05T18:00:00Z" \
  '[
    {"number":509,"body":"agent-log-incident: severe\nfingerprint: asgi-exception\n","closedAt":"2026-12-05T18:00:15Z"}
  ]
  | map(select((.body // "") | contains("agent-log-incident: severe"))
      | select((.body // "") | contains("fingerprint: " + $fp))
      | select((.closedAt // "") >= $cut)
      | .number)
  | .[0] // "none"' )
if [[ "$exact_miss" != "none" ]]; then
  echo "FAIL: exact fingerprint match should miss #509 sibling, got '$exact_miss'" >&2
  exit 1
fi

# Disabled escalate path.
out=$(AGENT_001_SEVERE_LOG_ESCALATE=0 "$ROOT/scripts/agent-001-escalate-severe-logs.sh" "$ctx_severe")
if [[ "$out" != "SKIP=escalate-disabled" ]]; then
  echo "FAIL: expected SKIP=escalate-disabled, got '$out'" >&2
  exit 1
fi

# Confirm loop wiring mentions lookback max + cooldown env (docs for operators).
if ! grep -q 'AGENT_001_LOG_LOOKBACK_MAX_HOURS' "$ROOT/agents2/pos-cursor-loop.sh"; then
  echo "FAIL: lookback max hours missing from pos-cursor-loop.sh" >&2
  exit 1
fi
if ! grep -q 'AGENT_001_SEVERE_COOLDOWN_HOURS' "$ROOT/scripts/agent-001-escalate-severe-logs.sh"; then
  echo "FAIL: cooldown hours missing from escalate script" >&2
  exit 1
fi
if ! grep -qF 'last_iso" < "$cutoff"' "$ROOT/agents2/pos-cursor-loop.sh"; then
  echo "FAIL: lookback clamp comparison missing in pos-cursor-loop.sh" >&2
  exit 1
fi
# Long-running loop must re-exec when the script changes so lookback/cooldown
# fixes are not stuck behind an Oct-era process (#509).
if ! grep -q 'maybe_reexec_loop_script' "$ROOT/agents2/pos-cursor-loop.sh"; then
  echo "FAIL: maybe_reexec_loop_script missing from pos-cursor-loop.sh (#509)" >&2
  exit 1
fi
if ! grep -q 'loop_script_fingerprint' "$ROOT/agents2/pos-cursor-loop.sh"; then
  echo "FAIL: loop_script_fingerprint missing from pos-cursor-loop.sh (#509)" >&2
  exit 1
fi
if ! grep -q 'AGENT_LOOP_SELF_REEXEC' "$ROOT/agents2/pos-cursor-loop.sh"; then
  echo "FAIL: AGENT_LOOP_SELF_REEXEC guard missing from pos-cursor-loop.sh (#509)" >&2
  exit 1
fi
# Related ASGI/ISE family matcher must be present in escalate (#518).
if ! grep -q 'asgi-exception+internal-server' "$ROOT/scripts/agent-001-escalate-severe-logs.sh"; then
  echo "FAIL: related ASGI family fingerprints missing from escalate script (#518)" >&2
  exit 1
fi
if ! grep -q 'asgi_family' "$ROOT/scripts/agent-001-escalate-severe-logs.sh"; then
  echo "FAIL: asgi_family matcher missing from escalate script (#518)" >&2
  exit 1
fi
if ! grep -q 'fingerprint: asgi-exception' "$ROOT/scripts/agent-001-escalate-severe-logs.sh"; then
  echo "FAIL: family contains(fingerprint: asgi-exception) missing from escalate (#518)" >&2
  exit 1
fi

echo "PASS: 001 lookback clamp + severe Traceback skip + closed-fingerprint cooldown (#492) + loop self-reexec (#509) + related ASGI family cooldown (#518)"
