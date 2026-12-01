#!/usr/bin/env python3
"""CHANGELOG helpers for agent git-sync (Unreleased bullet union).

Used by scripts/git-sync-development.sh so long-lived WIP on the agent host
does not leave CHANGELOG.md UU forever after pull --autostash.

Modes:
  resolve-unmerged  Only CHANGELOG.md unmerged → union Unreleased, write file
  park-local        Write local-only Unreleased bullets (vs HEAD) to a park file
  reapply-parked    Merge parked bullets into current CHANGELOG Unreleased

Disable via AGENT_GIT_SYNC_CHANGELOG_AUTO=0 in the shell wrapper.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

CONFLICT_START = re.compile(r"^<<<<<<< ")
CONFLICT_MID = re.compile(r"^=======\s*$")
CONFLICT_END = re.compile(r"^>>>>>>> ")
UNRELEASED_HDR = re.compile(r"^## \[Unreleased\]\s*$")
VERSION_HDR = re.compile(r"^## \[")
SECTION_HDR = re.compile(r"^### ")
BULLET = re.compile(r"^- ")


def run_git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True)


def changed_unmerged() -> list[str]:
    out = subprocess.check_output(
        ["git", "diff", "--name-only", "--diff-filter=U"], text=True
    )
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def strip_conflict_markers_union(text: str) -> str:
    """Replace each conflict hunk with the union of both sides (line-unique, order preserved)."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if CONFLICT_START.match(line.rstrip("\n")):
            i += 1
            left: list[str] = []
            while i < len(lines) and not CONFLICT_MID.match(lines[i].rstrip("\n")):
                left.append(lines[i])
                i += 1
            if i >= len(lines):
                raise ValueError("conflict missing =======")
            i += 1  # skip =======
            right: list[str] = []
            while i < len(lines) and not CONFLICT_END.match(lines[i].rstrip("\n")):
                right.append(lines[i])
                i += 1
            if i >= len(lines):
                raise ValueError("conflict missing >>>>>>>")
            i += 1  # skip >>>>>>>
            seen: set[str] = set()
            merged: list[str] = []
            for side in (left, right):
                for ln in side:
                    key = ln.rstrip("\n")
                    if key in seen:
                        continue
                    seen.add(key)
                    merged.append(ln if ln.endswith("\n") else ln + "\n")
            out.extend(merged)
            continue
        out.append(line if line.endswith("\n") else line + "\n")
        i += 1
    result = "".join(out)
    if "<<<<<<<" in result or ">>>>>>>" in result:
        raise ValueError("conflict markers remain after union")
    return result


def split_unreleased(text: str) -> tuple[str, str, str]:
    """Return (before_unreleased_incl_header, unreleased_body, after)."""
    lines = text.splitlines(keepends=True)
    start = None
    end = None
    for idx, ln in enumerate(lines):
        if UNRELEASED_HDR.match(ln.rstrip("\n")):
            start = idx
            continue
        if start is not None and end is None and VERSION_HDR.match(ln.rstrip("\n")):
            end = idx
            break
    if start is None:
        raise ValueError("no ## [Unreleased] section")
    if end is None:
        end = len(lines)
    before = "".join(lines[: start + 1])
    body = "".join(lines[start + 1 : end])
    after = "".join(lines[end:])
    return before, body, after


def parse_sections(body: str) -> dict[str, list[str]]:
    """Map ### Section -> list of bullet lines (without trailing newline variants normalized)."""
    sections: dict[str, list[str]] = {}
    order: list[str] = []
    current: str | None = None
    for ln in body.splitlines():
        if SECTION_HDR.match(ln):
            current = ln.strip()
            if current not in sections:
                sections[current] = []
                order.append(current)
            continue
        if current is None:
            continue
        if BULLET.match(ln):
            sections[current].append(ln.rstrip())
    sections["__order__"] = order  # type: ignore[assignment]
    return sections


def format_unreleased_body(sec_a: dict[str, list[str]], sec_b: dict[str, list[str]]) -> str:
    order: list[str] = []
    for key in ("__order__",):
        pass
    for src in (sec_a, sec_b):
        for name in src.get("__order__", []):  # type: ignore[arg-type]
            if name not in order and name != "__order__":
                order.append(name)
    # Prefer canonical Keep-a-Changelog order when present
    preferred = ["### Added", "### Changed", "### Fixed", "### Removed", "### Deprecated", "### Security"]
    ordered = [h for h in preferred if h in order or h in sec_a or h in sec_b]
    for h in order:
        if h not in ordered:
            ordered.append(h)
    parts: list[str] = ["\n"]
    for hdr in ordered:
        bullets: list[str] = []
        seen: set[str] = set()
        for src in (sec_a, sec_b):
            for b in src.get(hdr, []):
                if b in seen:
                    continue
                seen.add(b)
                bullets.append(b)
        parts.append(hdr + "\n")
        parts.append("\n")
        for b in bullets:
            parts.append(b + "\n")
        parts.append("\n")
    return "".join(parts)


def union_unreleased_texts(base: str, other: str) -> str:
    before, body_a, after = split_unreleased(base)
    _, body_b, _ = split_unreleased(other)
    sec_a = parse_sections(body_a)
    sec_b = parse_sections(body_b)
    new_body = format_unreleased_body(sec_a, sec_b)
    return before + new_body + after


def extract_local_only_bullets(worktree: str, head: str) -> list[str]:
    """Bullets present in worktree Unreleased but not in HEAD Unreleased."""
    try:
        _, body_w, _ = split_unreleased(worktree)
        _, body_h, _ = split_unreleased(head)
    except ValueError:
        return []
    head_bullets: set[str] = set()
    for ln in body_h.splitlines():
        if BULLET.match(ln):
            head_bullets.add(ln.rstrip())
    local: list[str] = []
    for ln in body_w.splitlines():
        if BULLET.match(ln):
            b = ln.rstrip()
            if b not in head_bullets and b not in local:
                local.append(b)
    return local


def inject_bullets(changelog: str, bullets: list[str]) -> str:
    if not bullets:
        return changelog
    before, body, after = split_unreleased(changelog)
    sec = parse_sections(body)
    # Put unknown WIP bullets under Changed unless they already name a section in park file
    # Park file format: plain "- **" lines; classify by simple heuristics
    for b in bullets:
        target = "### Changed"
        low = b.lower()
        if "fix" in low or "bug" in low:
            target = "### Fixed"
        elif "add" in low or "new " in low:
            target = "### Added"
        if target not in sec:
            sec[target] = []
            order = sec.get("__order__", [])
            if isinstance(order, list) and target not in order:
                order.append(target)
                sec["__order__"] = order  # type: ignore[assignment]
        if b not in sec[target]:
            # Prefer keep original section if bullet already somewhere
            already = False
            for hdr, lst in sec.items():
                if hdr == "__order__":
                    continue
                if b in lst:
                    already = True
                    break
            if not already:
                sec[target].append(b)
    new_body = format_unreleased_body(sec, {"__order__": []})
    return before + new_body + after


def cmd_resolve_unmerged(path: Path) -> int:
    unmerged = changed_unmerged()
    if unmerged != ["CHANGELOG.md"]:
        print(
            f"git-sync-merge-changelog: refuse auto-resolve; unmerged={unmerged!r}",
            file=sys.stderr,
        )
        return 1
    text = path.read_text(encoding="utf-8")
    if CONFLICT_START.search(text):
        resolved = strip_conflict_markers_union(text)
    else:
        # Index stages during stash/merge conflict
        try:
            ours = run_git("show", ":2:CHANGELOG.md")
            theirs = run_git("show", ":3:CHANGELOG.md")
        except subprocess.CalledProcessError as e:
            print(f"git-sync-merge-changelog: cannot read stages: {e}", file=sys.stderr)
            return 1
        resolved = union_unreleased_texts(ours, theirs)
        # Preserve any non-Unreleased tail from ours (upstream after pull)
        # union_unreleased_texts already keeps ours "after"
    path.write_text(resolved, encoding="utf-8")
    if "<<<<<<<" in resolved or ">>>>>>>" in resolved:
        print("git-sync-merge-changelog: markers remain", file=sys.stderr)
        return 1
    print("git-sync-merge-changelog: resolved CHANGELOG.md Unreleased union")
    return 0


def cmd_park_local(path: Path, park: Path) -> int:
    work = path.read_text(encoding="utf-8")
    try:
        head = run_git("show", "HEAD:CHANGELOG.md")
    except subprocess.CalledProcessError:
        park.write_text("", encoding="utf-8")
        print("git-sync-merge-changelog: no HEAD CHANGELOG; empty park")
        return 0
    bullets = extract_local_only_bullets(work, head)
    park.parent.mkdir(parents=True, exist_ok=True)
    park.write_text("\n".join(bullets) + ("\n" if bullets else ""), encoding="utf-8")
    print(f"git-sync-merge-changelog: parked {len(bullets)} local Unreleased bullet(s)")
    return 0


def cmd_reapply_parked(path: Path, park: Path) -> int:
    if not park.is_file():
        return 0
    bullets = [ln.rstrip() for ln in park.read_text(encoding="utf-8").splitlines() if BULLET.match(ln)]
    if not bullets:
        park.unlink(missing_ok=True)
        return 0
    text = path.read_text(encoding="utf-8")
    path.write_text(inject_bullets(text, bullets), encoding="utf-8")
    park.unlink(missing_ok=True)
    print(f"git-sync-merge-changelog: reapplied {len(bullets)} parked bullet(s)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "mode",
        choices=("resolve-unmerged", "park-local", "reapply-parked"),
    )
    ap.add_argument("--changelog", default="CHANGELOG.md")
    ap.add_argument(
        "--park-file",
        default="tmp/agent-changelog-unreleased.park",
    )
    args = ap.parse_args()
    root = Path(run_git("rev-parse", "--show-toplevel").strip())
    os.chdir(root)
    path = Path(args.changelog)
    park = Path(args.park_file)
    if args.mode == "resolve-unmerged":
        return cmd_resolve_unmerged(path)
    if args.mode == "park-local":
        return cmd_park_local(path, park)
    return cmd_reapply_parked(path, park)


if __name__ == "__main__":
    sys.exit(main())
