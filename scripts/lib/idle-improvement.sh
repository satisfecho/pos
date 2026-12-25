#!/usr/bin/env bash
# Helpers for the idle-improvement preflight (#673). Safe to source.

idle_iso_age_seconds() {
  local iso="${1:-}"
  [[ -n "$iso" ]] || { echo 999999999; return 0; }
  python3 - "$iso" <<'PY'
import sys
from datetime import datetime, timezone
raw = sys.argv[1].strip()
try:
    dt = datetime.strptime(raw[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
except ValueError:
    print(999999999)
    raise SystemExit(0)
print(max(0, int((datetime.now(timezone.utc) - dt).total_seconds())))
PY
}

idle_last_iso_from_stamp() {
  local f="${1:-}"
  [[ -f "$f" ]] || return 0
  grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$f" 2>/dev/null | tail -1 || true
}

idle_count_root_glob() {
  local dir="$1"
  shift
  local n=0 g f
  shopt -s nullglob
  for g in "$@"; do
    for f in "$dir"/$g; do
      [[ -f "$f" ]] || continue
      n=$((n + 1))
    done
  done
  shopt -u nullglob
  echo "$n"
}

# Parked waiting-for-human FEAT files do not count as live product work.
idle_feat_is_parked() {
  local f="$1"
  grep -qiE 'waiting for human|\*\*Waiting notice posted:\*\*' "$f" 2>/dev/null
}

idle_count_actionable_feat() {
  local dir="$1"
  local n=0 f
  shopt -s nullglob
  for f in "$dir"/FEAT-*.md; do
    [[ -f "$f" ]] || continue
    if idle_feat_is_parked "$f"; then
      continue
    fi
    n=$((n + 1))
  done
  shopt -u nullglob
  echo "$n"
}

# Oldest stamp wins. Tie-break: security/bugs before docs (019, 016, 015, 014, 018, 008).
# Candidates are "id:age_seconds" pairs. Prints winning id or empty.
idle_pick_oldest() {
  python3 - "$@" <<'PY'
import sys
order = {"019": 0, "016": 1, "015": 2, "014": 3, "018": 4, "008": 5}
best = None
for raw in sys.argv[1:]:
    if ":" not in raw:
        continue
    cid, age_s = raw.split(":", 1)
    try:
        age = int(age_s)
    except ValueError:
        continue
    rank = order.get(cid, 99)
    key = (-age, rank, cid)
    if best is None or key < best[0]:
        best = (key, cid)
print(best[1] if best else "")
PY
}
