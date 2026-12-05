#!/usr/bin/env bash
# Preflight for agent 013 (weekly blog): ~7-day CHANGELOG / closed-task digest.
# Writes digest to CTX (or stdout); emits G013_* lines for pos-cursor-loop.sh.
#
# Usage: weekly-blog-preflight.sh [digest_file]
# Env: POS_REPO_ROOT, WEEKLY_BLOG_PREFLIGHT_READONLY=1 (skip last-scan write)

set -euo pipefail

ROOT="${POS_REPO_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STATE_DIR="${ROOT}/agents2/013-weekly-blog"
STATE_FILE="${AGENT_013_STATE:-${STATE_DIR}/last-scan.json}"
STAMP_FILE="${STATE_DIR}/time-of-last-review.txt"
CHANGELOG="${ROOT}/CHANGELOG.md"
DONE_DIR="${ROOT}/agents2/tasks/done"
NEWS_DIR="${ROOT}/front/public/news"
CTX="${1:-}"

mkdir -p "$STATE_DIR"
if [[ -n "$CTX" ]]; then
  mkdir -p "$(dirname "$CTX")"
  : >"$CTX"
fi

emit() {
  if [[ -n "$CTX" ]]; then
    echo "$*" >>"$CTX"
  else
    echo "$*"
  fi
}

LAST_ISO=""
if [[ -f "$STAMP_FILE" ]]; then
  LAST_ISO=$(grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z' "$STAMP_FILE" 2>/dev/null | tail -1 || true)
fi

# Python owns counts + human digest body; prints G013_* on stdout after a --- marker.
RESULT="$(
  LAST_ISO="$LAST_ISO" CHANGELOG="$CHANGELOG" DONE_DIR="$DONE_DIR" NEWS_DIR="$NEWS_DIR" python3 <<'PY'
import json, os, re
from datetime import datetime, timezone, timedelta
from pathlib import Path

last_iso = (os.environ.get("LAST_ISO") or "").strip()
changelog = Path(os.environ["CHANGELOG"])
done_dir = Path(os.environ["DONE_DIR"])
news_dir = Path(os.environ["NEWS_DIR"])
now = datetime.now(timezone.utc)

if last_iso:
    try:
        since = datetime.strptime(last_iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        since = now - timedelta(days=7)
else:
    since = now - timedelta(days=7)
since_date = since.date()
days = max(0, (now.date() - since.date()).days) if last_iso else 999
weekly_due = 1 if days >= 7 else 0

text = changelog.read_text(encoding="utf-8", errors="replace") if changelog.is_file() else ""
hits = []
for m in re.finditer(r"^## \[([^\]]+)\] - (\d{4}-\d{2}-\d{2})\s*$", text, re.M):
    ver, day = m.group(1), m.group(2)
    if ver.lower() == "unreleased":
        continue
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        continue
    if d < since_date:
        continue
    start = m.end()
    nxt = re.search(r"^## \[", text[start:], re.M)
    block = text[start : start + (nxt.start() if nxt else len(text))]
    bullets = []
    section = None
    for line in block.splitlines():
        if line.startswith("### Added"):
            section = "Added"
        elif line.startswith("### Changed"):
            section = "Changed"
        elif line.startswith("### Fixed"):
            section = "Fixed"
        elif line.startswith("## "):
            section = None
        elif line.startswith("- ") and section in ("Added", "Changed"):
            bullet = re.sub(r"\s*\(#\d+\)", "", line[2:].strip())
            if re.search(r"(?i)redmine|password|api key|\bsecret\b|webhook", bullet):
                continue
            bullets.append(f"{section}: {bullet[:160]}")
    if bullets:
        hits.append((day, ver, bullets[:8]))

closed = []
if done_dir.is_dir():
    for p in done_dir.rglob("CLOSED-*.md"):
        parts = p.parts
        try:
            idx = parts.index("done")
            d = datetime(int(parts[idx + 1]), int(parts[idx + 2]), int(parts[idx + 3])).date()
        except Exception:
            continue
        if d >= since_date:
            closed.append(p.name)

existing = []
idx = news_dir / "index.json"
if idx.is_file():
    try:
        existing = [row.get("slug", "") for row in json.loads(idx.read_text(encoding="utf-8"))]
    except Exception:
        existing = []

material = 1 if hits or closed else 0
lines = []
lines.append(f"pos-agent-loop 013 weekly-blog preflight — {now.strftime('%Y-%m-%dT%H:%M:%SZ')} (UTC)")
lines.append("repo: satisfecho/pos")
lines.append(f"last_review: {last_iso or 'never'}  days_since: {days}  weekly_due: {weekly_due}")
lines.append("")
lines.append("=== Material scan (Added/Changed since last stamp / 7d) ===")
if not hits and not closed:
    lines.append("No material CHANGELOG Added/Changed or CLOSED tasks in window.")
for day, ver, bullets in hits[:6]:
    lines.append(f"CHANGELOG {day} [{ver}] ({len(bullets)} sample bullets)")
    for b in bullets[:5]:
        lines.append(f"  - {b}")
if closed:
    lines.append(f"CLOSED tasks in window: {len(closed)}")
    for name in closed[:8]:
        lines.append(f"  - {name}")
lines.append("")
lines.append("Existing news slugs: " + (", ".join(existing) if existing else "(none)"))
lines.append("Publish path: front/public/news/<slug>.md + update index.json (newest first).")
lines.append("Empty week: open needs-human issue with body key weekly-blog: empty-week@YYYY-Www;")
lines.append("  Discord only if POS_NEWS_DISCORD_WEBHOOK_URL is set (never paste the URL into posts/tasks).")
lines.append("Cap: at most one automated weekly post unless a human asks for more.")
lines.append("")
lines.append("=== Preflight summary ===")
lines.append(
    f"G013_OK=1 G013_DAYS_SINCE_LAST_REVIEW={days} G013_WEEKLY_DUE={weekly_due} "
    f"G013_MATERIAL={material} G013_CHANGELOG_HITS={len(hits)} G013_CLOSED_HITS={len(closed)}"
)
print("\n".join(lines))
print("---G013---")
print(f"G013_OK=1")
print(f"G013_DAYS_SINCE_LAST_REVIEW={days}")
print(f"G013_WEEKLY_DUE={weekly_due}")
print(f"G013_MATERIAL={material}")
print(f"G013_CHANGELOG_HITS={len(hits)}")
print(f"G013_CLOSED_HITS={len(closed)}")
print("---STATE---")
print(json.dumps({
    "updated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "last_review": last_iso or None,
    "material": material,
    "changelog_hits": len(hits),
    "closed_hits": len(closed),
}))
PY
)"

DIGEST="${RESULT%%---G013---*}"
REST="${RESULT#*---G013---}"
G013_BLOCK="${REST%%---STATE---*}"
STATE_JSON="${REST#*---STATE---}"
STATE_JSON="$(echo "$STATE_JSON" | sed '/^$/d' | head -1)"

emit "$DIGEST"
# Machine lines also in digest file for loop grep
while IFS= read -r line; do
  [[ -z "$line" ]] && continue
  emit "$line"
done <<<"$G013_BLOCK"

if [[ "${WEEKLY_BLOG_PREFLIGHT_READONLY:-1}" != "1" && -n "$STATE_JSON" ]]; then
  printf '%s\n' "$STATE_JSON" >"$STATE_FILE"
fi
