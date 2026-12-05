#!/usr/bin/env bash
# Regression: night promote window helpers (scripts/lib/promote-window.sh).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/promote-window.sh
source "$ROOT/scripts/lib/promote-window.sh"

fail() { echo "FAIL: $*" >&2; exit 1; }

# --- hhmm parse ---
[[ "$(promote_hhmm_to_minutes 02:00)" == "120" ]] || fail "02:00 -> 120"
[[ "$(promote_hhmm_to_minutes 05:00)" == "300" ]] || fail "05:00 -> 300"
[[ "$(promote_hhmm_to_minutes 23:59)" == "1439" ]] || fail "23:59 -> 1439"
promote_hhmm_to_minutes 24:00 >/dev/null 2>&1 && fail "24:00 should be invalid"
promote_hhmm_to_minutes 2:0 >/dev/null 2>&1 && fail "2:0 should be invalid"

# --- same-day window 02:00-05:00 (end exclusive) ---
promote_minutes_in_window 120 120 300 || fail "02:00 should be inside"
promote_minutes_in_window 180 120 300 || fail "03:00 should be inside"
promote_minutes_in_window 299 120 300 || fail "04:59 should be inside"
promote_minutes_in_window 300 120 300 && fail "05:00 should be outside (exclusive end)"
promote_minutes_in_window 119 120 300 && fail "01:59 should be outside"
promote_minutes_in_window 720 120 300 && fail "12:00 should be outside"

# --- wrap window 23:00-05:00 ---
promote_minutes_in_window $((23 * 60)) $((23 * 60)) 300 || fail "23:00 wrap inside"
promote_minutes_in_window 0 $((23 * 60)) 300 || fail "00:00 wrap inside"
promote_minutes_in_window 299 $((23 * 60)) 300 || fail "04:59 wrap inside"
promote_minutes_in_window 300 $((23 * 60)) 300 && fail "05:00 wrap outside"
promote_minutes_in_window $((12 * 60)) $((23 * 60)) 300 && fail "12:00 wrap outside"

# --- empty window (start == end) never active ---
promote_minutes_in_window 120 120 120 && fail "empty window must never allow"

# --- promote_window_allows_now with env + override clock ---
export AGENT_PROMOTE_WINDOW=1
export AGENT_PROMOTE_WINDOW_START=02:00
export AGENT_PROMOTE_WINDOW_END=05:00
export AGENT_PROMOTE_WINDOW_TZ=Europe/Madrid

promote_window_allows_now 03:30 || fail "03:30 should allow"
promote_window_allows_now 12:00 && fail "12:00 should deny"
promote_window_allows_now 05:00 && fail "05:00 should deny (exclusive)"

AGENT_PROMOTE_WINDOW=0 promote_window_allows_now 12:00 || fail "WINDOW=0 must allow any hour"

echo "OK: promote window helpers"
