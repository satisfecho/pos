"""Unit tests for access-log credential redaction (#680).

Run from repo root (no Docker required):
  python3 ws-bridge/test_log_redact.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_WS = Path(__file__).resolve().parent
if str(_WS) not in sys.path:
    sys.path.insert(0, str(_WS))

from log_redact import (  # noqa: E402
    redact_path,
    redact_query_mapping,
    redact_query_string,
    redact_uri,
    safe_headers,
)

_REPO = Path(__file__).resolve().parents[1]
_HAPROXY_CFGS = (
    _REPO / "haproxy" / "haproxy.prod.cfg",
    _REPO / "haproxy" / "haproxy.cfg",
    _REPO / "haproxy" / "haproxy.dev.cfg",
)


class LogRedactTests(unittest.TestCase):
    def test_query_token_redacted(self) -> None:
        secret = "header.payload.sig"
        raw = f"token={secret}&foo=1"
        out = redact_query_string(raw)
        self.assertNotIn(secret, out)
        self.assertIn("token=REDACTED", out)
        self.assertIn("foo=1", out)

    def test_uri_and_table_path_redacted(self) -> None:
        secret = "table-capability-value"
        path = f"/ws/table/{secret}"
        self.assertNotIn(secret, redact_path(path))
        uri = redact_uri("/tenant/1", "token=abc.def.ghi")
        self.assertEqual(uri, "/tenant/1?token=REDACTED")
        self.assertNotIn("abc.def.ghi", uri)

    def test_query_mapping_and_headers(self) -> None:
        mapped = redact_query_mapping({"token": "secret-value", "x": "1"})
        self.assertEqual(mapped["token"], "REDACTED")
        self.assertEqual(mapped["x"], "1")
        headers = safe_headers(
            {
                "Authorization": "Bearer secret",
                "Cookie": "access_token=secret",
                "Upgrade": "websocket",
            }
        )
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("Cookie", headers)
        self.assertEqual(headers["Upgrade"], "websocket")

    def test_haproxy_configs_redact_token_query(self) -> None:
        for cfg in _HAPROXY_CFGS:
            text = cfg.read_text(encoding="utf-8")
            self.assertIn("log-format", text, cfg.name)
            self.assertIn("token=REDACTED", text, cfg.name)
            self.assertIn("txn.safe_uri", text, cfg.name)
            log_format_lines = [
                line for line in text.splitlines() if line.strip().startswith("log-format")
            ]
            self.assertTrue(log_format_lines, cfg.name)
            for line in log_format_lines:
                self.assertNotRegex(line, r'(?<![A-Za-z])%r\b')
                self.assertNotIn("%{+Q}r", line, cfg.name)
            self.assertNotIn("capture query", text, cfg.name)


if __name__ == "__main__":
    unittest.main()
