#!/usr/bin/env python3
"""Host-side checks for ESC/POS CR+LF (run: python3 scripts/print-agent/test_render_escpos.py)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from print_agent import render_escpos  # noqa: E402


def main() -> int:
    data = render_escpos("RECEIPT\nOrder #1\nTable: T01\n")
    assert b"Order #1\r\n" in data, data
    assert b"Table: T01\r\n" in data, data
    assert b"Order #1\nTable" not in data, data
    assert data.startswith(b"\x1b@")
    assert b"\x1ba\x01" in data
    assert b"RECEIPT\r\n" in data
    print("ok: CR+LF and title emphasis present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
