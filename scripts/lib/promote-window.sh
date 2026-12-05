# Promote night-window helpers (sourced by promote-development-to-master.sh and tests).
# Defaults: Europe/Madrid 02:00-05:00 (end exclusive). Disable with AGENT_PROMOTE_WINDOW=0.

# Parse HH:MM (24h) to minutes since midnight. Prints integer or returns 1.
promote_hhmm_to_minutes() {
  local hhmm="$1"
  local h m
  if [[ ! "$hhmm" =~ ^([0-9]{1,2}):([0-9]{2})$ ]]; then
    return 1
  fi
  h=$((10#${BASH_REMATCH[1]}))
  m=$((10#${BASH_REMATCH[2]}))
  if (( h < 0 || h > 23 || m < 0 || m > 59 )); then
    return 1
  fi
  echo $((h * 60 + m))
}

# True (exit 0) if now_min is inside [start_min, end_min) with optional midnight wrap.
# Equal start and end means the window is empty (never active).
promote_minutes_in_window() {
  local now_min="$1"
  local start_min="$2"
  local end_min="$3"
  if (( start_min == end_min )); then
    return 1
  fi
  if (( start_min < end_min )); then
    (( now_min >= start_min && now_min < end_min ))
  else
    # Wrap past midnight: e.g. 23:00-05:00
    (( now_min >= start_min || now_min < end_min ))
  fi
}

# Current local HH:MM in AGENT_PROMOTE_WINDOW_TZ (default Europe/Madrid).
promote_window_now_hhmm() {
  local tz="${AGENT_PROMOTE_WINDOW_TZ:-Europe/Madrid}"
  TZ="$tz" date +%H:%M
}

# Exit 0 if promote window gate is off or current time is inside the window.
# Env: AGENT_PROMOTE_WINDOW (default 1), START/END HH:MM, TZ.
# Optional arg: override "now" as HH:MM for tests.
promote_window_allows_now() {
  local enabled="${AGENT_PROMOTE_WINDOW:-1}"
  if [[ "$enabled" == "0" ]]; then
    return 0
  fi
  local start_s="${AGENT_PROMOTE_WINDOW_START:-02:00}"
  local end_s="${AGENT_PROMOTE_WINDOW_END:-05:00}"
  local now_s="${1:-}"
  local start_m end_m now_m
  if [[ -z "$now_s" ]]; then
    now_s="$(promote_window_now_hhmm)"
  fi
  start_m="$(promote_hhmm_to_minutes "$start_s")" || return 1
  end_m="$(promote_hhmm_to_minutes "$end_s")" || return 1
  now_m="$(promote_hhmm_to_minutes "$now_s")" || return 1
  promote_minutes_in_window "$now_m" "$start_m" "$end_m"
}
