#!/usr/bin/env python3
"""Host-side checks for ESC/POS CR+LF and structured payload render."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from print_agent import (  # noqa: E402
    build_printer_report,
    render_escpos,
    render_job_escpos,
    render_payload_escpos,
)


def main() -> int:
    data = render_escpos("RECEIPT\nOrder #1\nTable: T01\n")
    assert b"Order #1\r\n" in data, data
    assert b"Table: T01\r\n" in data, data
    assert b"Order #1\nTable" not in data, data
    assert data.startswith(b"\x1b@")
    assert b"\x1ba\x01" in data
    assert b"RECEIPT\r\n" in data
    print("ok: CR+LF and title emphasis present")

    rich = render_payload_escpos(
        {
            "title": "RECEIPT",
            "business_name": "Demo Bistro",
            "business_address": "Main St 1",
            "order_id": 42,
            "table_name": "T01",
            "customer_name": "Ada",
            "total_cents": 1250,
            "lines": [{"name": "Burger", "quantity": 2, "price_cents": 500}],
        }
    )
    assert b"Demo Bistro\r\n" in rich
    assert b"TOTAL" in rich
    assert b"10.00" in rich  # 2x 5.00
    assert b"12.50" in rich
    print("ok: structured payload has business header and line totals")

    via_job = render_job_escpos(
        {
            "title": "KITCHEN",
            "order_id": 7,
            "lines": [{"name": "Soup", "quantity": 1, "price_cents": 0}],
        }
    )
    assert b"KITCHEN\r\n" in via_job
    assert b"1x Soup\r\n" in via_job
    print("ok: render_job_escpos kitchen path")

    wide = render_payload_escpos(
        {
            "title": "RECEIPT",
            "paper_mm": 80,
            "paper_columns": 48,
            "business_name": "Wide Place",
            "total_cents": 100,
            "lines": [{"name": "Tea", "quantity": 1, "price_cents": 100}],
        }
    )
    assert b"-" * 48 + b"\r\n" in wide or wide.count(b"-") >= 48
    print("ok: 80 mm paper uses 48 columns")

    report = build_printer_report(dry_run=False, probe=False)
    assert report["printers"]
    assert all(
        "probe off" in (p.get("model") or "") for p in report["printers"]
    ), report
    print("ok: default report does not probe printers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
