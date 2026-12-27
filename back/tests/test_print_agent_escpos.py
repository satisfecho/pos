"""Receipt plain_text helpers + ESC/POS CR+LF (agent script when mounted)."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


def _print_agent_path() -> Path | None:
    """Repo `scripts/print-agent/print_agent.py` when the whole repo is visible."""
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "scripts" / "print-agent" / "print_agent.py",
        Path("/app/../scripts/print-agent/print_agent.py").resolve(),
        Path("/development/pos/scripts/print-agent/print_agent.py"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


class TestReceiptPad(unittest.TestCase):
    def test_pad_columns(self):
        from app.print_service import _pad_columns

        line = _pad_columns("2x Burger", "12.50", width=32)
        self.assertEqual(len(line), 32)
        self.assertTrue(line.startswith("2x Burger"))
        self.assertTrue(line.endswith("12.50"))


@unittest.skipUnless(_print_agent_path() is not None, "print_agent.py not mounted in this environment")
class TestRenderEscpos(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        path = _print_agent_path()
        assert path is not None
        spec = importlib.util.spec_from_file_location("print_agent_under_test", path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cls.mod = mod

    def test_uses_crlf_not_bare_lf(self):
        data = self.mod.render_escpos("RECEIPT\nOrder #1\nTable: T01\n")
        self.assertIn(b"Order #1\r\n", data)
        self.assertIn(b"Table: T01\r\n", data)
        self.assertNotIn(b"Order #1\nTable", data)

    def test_title_gets_center_and_size_commands(self):
        data = self.mod.render_escpos("RECEIPT\nOrder #1\n")
        self.assertTrue(data.startswith(b"\x1b@"))
        self.assertIn(b"\x1ba\x01", data)
        self.assertIn(b"\x1b!\x30", data)
        self.assertIn(b"RECEIPT\r\n", data)
        self.assertIn(b"\x1ba\x00", data)

    def test_compact_kitchen_payload_omits_long_header(self):
        payload = {
            "title": "KITCHEN",
            "kitchen_layout": "compact",
            "station_label": "KITCHEN",
            "place_label": "T01",
            "short_order": "#42",
            "order_id": 42,
            "printed_at": "2026-12-26 18:23",
            "paper_columns": 32,
            "business_name": "Should Not Print",
            "lines": [{"name": "Burger", "quantity": 1, "notes": None}],
        }
        lines = self.mod._payload_text_lines(payload)
        text = "\n".join(lines)
        self.assertIn("KITCHEN", text)
        self.assertIn("18:23", text)
        self.assertIn("T01", text)
        self.assertIn("1x Burger", text)
        self.assertIn("#42", text)
        self.assertNotIn("Should Not Print", text)
        self.assertNotIn("Order #42", text)
        self.assertNotIn("Customer:", text)
        classic = dict(payload)
        classic["kitchen_layout"] = "classic"
        classic_text = "\n".join(self.mod._payload_text_lines(classic))
        self.assertGreater(len(classic_text), len(text))
        self.assertIn("Should Not Print", classic_text)


if __name__ == "__main__":
    unittest.main()
