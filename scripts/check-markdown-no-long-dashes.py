#!/usr/bin/env python3
"""Fail when first-party Markdown / Cursor rules use typographic long dashes.

Banned code points (see .cursor/rules/markdown-no-long-dashes.mdc):
  U+2014 em dash, U+2013 en dash, U+2012 figure dash, U+2212 Unicode minus

Prefer ASCII hyphen `-`. Intentional ASCII `--` in shell examples is fine.

Exit codes:
  0 - clean
  1 - one or more hits
  2 - usage / IO error

Examples (from repo root):
  python3 scripts/check-markdown-no-long-dashes.py
  python3 scripts/check-markdown-no-long-dashes.py --staged
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

BANNED = {
    "\u2014": "em dash (U+2014)",
    "\u2013": "en dash (U+2013)",
    "\u2012": "figure dash (U+2012)",
    "\u2212": "Unicode minus (U+2212)",
}

SKIP_DIR_NAMES = {
    "node_modules",
    ".git",
    "tmp",
    "dist",
    "coverage",
    "venv",
    ".venv",
    "__pycache__",
    ".angular",
    "uploads",
}


def script_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def git_toplevel(cwd: Path | None = None) -> Path | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return Path(out.decode("utf-8", errors="replace").strip())


def is_ignored_rel(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    if "/node_modules/" in f"/{norm}/" or norm.startswith("node_modules/"):
        return True
    if "/tasks/done/" in f"/{norm}/":
        return True
    if norm.startswith("tmp/") or "/tmp/" in f"/{norm}/":
        return True
    return False


def iter_live_markdown(root: Path) -> list[Path]:
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES]
        parts = Path(dirpath).parts
        if "tasks" in parts and "done" in parts:
            dirnames[:] = []
            continue
        for name in filenames:
            if not (name.endswith(".md") or name.endswith(".mdc")):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            if is_ignored_rel(rel):
                continue
            out.append(path)
    return out


def scan_text(rel: str, text: str) -> list[str]:
    hits: list[str] = []
    for i, line in enumerate(text.splitlines(), 1):
        for ch, label in BANNED.items():
            if ch in line:
                hits.append(f"{rel}:{i}: {label}")
                break
    return hits


def scan_workdir(root: Path) -> list[str]:
    hits: list[str] = []
    for path in iter_live_markdown(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            hits.append(f"{rel}: read error: {exc}")
            continue
        hits.extend(scan_text(rel, text))
    return hits


def scan_staged(root: Path) -> list[str]:
    try:
        out = subprocess.check_output(
            ["git", "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"],
            cwd=root,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    if not out:
        return []

    hits: list[str] = []
    for rel in out.decode("utf-8", errors="replace").split("\0"):
        if not rel:
            continue
        if not (rel.endswith(".md") or rel.endswith(".mdc")):
            continue
        if is_ignored_rel(rel):
            continue
        try:
            blob = subprocess.check_output(
                ["git", "show", f":{rel}"],
                cwd=root,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.CalledProcessError:
            continue
        if b"\0" in blob[:2048]:
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue
        hits.extend(scan_text(rel, text))
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail when .md/.mdc files contain typographic long dashes."
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="Scan only staged .md/.mdc blobs (for pre-commit).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Repo root (default: git toplevel or parent of scripts/).",
    )
    args = parser.parse_args()

    if args.root is not None:
        root = args.root.resolve()
    elif args.staged:
        top = git_toplevel()
        root = top if top is not None else script_repo_root()
    else:
        root = script_repo_root()

    if not root.is_dir():
        sys.stderr.write(f"error: root is not a directory: {root}\n")
        return 2

    hits = scan_staged(root) if args.staged else scan_workdir(root)
    if not hits:
        return 0

    sys.stderr.write(
        "check-markdown-no-long-dashes: typographic long dashes found "
        "(use ASCII '-' per .cursor/rules/markdown-no-long-dashes.mdc):\n"
    )
    for hit in hits[:80]:
        sys.stderr.write(f"  - {hit}\n")
    if len(hits) > 80:
        sys.stderr.write(f"  ... and {len(hits) - 80} more\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
