#!/usr/bin/env python3
"""Fail if front/package.json has non-exact versions or lockfile drifts.

Supply-chain guard: exact pins only, lockfile root must match package.json,
every direct dep node_modules entry must have integrity when resolved.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG_PATH = ROOT / "front" / "package.json"
LOCK_PATH = ROOT / "front" / "package-lock.json"

EXACT = re.compile(r"^\d+\.\d+\.\d+(?:[.+-][0-9A-Za-z.-]+)?$")


def main() -> int:
    errors: list[str] = []
    if not PKG_PATH.is_file() or not LOCK_PATH.is_file():
        print("FAIL: missing front/package.json or package-lock.json", file=sys.stderr)
        return 1

    pkg = json.loads(PKG_PATH.read_text(encoding="utf-8"))
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    root = (lock.get("packages") or {}).get("") or {}

    direct: dict[str, str] = {}
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, ver in (pkg.get(section) or {}).items():
            if not isinstance(ver, str):
                errors.append(f"{section} {name}: version not a string ({ver!r})")
                continue
            if ver.startswith(("file:", "workspace:", "link:")):
                continue
            if not EXACT.match(ver):
                errors.append(f"{section} {name}: not exact pin ({ver!r})")
            direct[name] = ver

    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, ver in (root.get(section) or {}).items():
            want = direct.get(name)
            if want is None:
                continue
            if ver != want:
                errors.append(
                    f"lock root {section} {name}: {ver!r} != package.json {want!r}"
                )

    packages = lock.get("packages") or {}
    for name, want in sorted(direct.items()):
        key = f"node_modules/{name}"
        node = packages.get(key) or {}
        got = node.get("version")
        if got != want:
            errors.append(f"{key} version {got!r} != package.json {want!r}")
        if node.get("resolved") and not node.get("integrity"):
            errors.append(f"{key}: resolved URL without integrity hash")

    if errors:
        print(f"FAIL: {len(errors)} npm pin problem(s)", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(
        f"OK: {len(direct)} direct deps exact-pinned; "
        f"lockfile root + integrity checks passed"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
