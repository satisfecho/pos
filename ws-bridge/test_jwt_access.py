"""Unit tests for staff WebSocket JWT type isolation (#676).

Run from repo root (no Docker required):
  python3 ws-bridge/test_jwt_access.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

_WS = Path(__file__).resolve().parent
if str(_WS) not in sys.path:
    sys.path.insert(0, str(_WS))

from jwt_access import payload_is_completed_staff_access  # noqa: E402


class JwtAccessTypeTests(unittest.TestCase):
    def test_legacy_and_access_types_allowed(self) -> None:
        self.assertTrue(payload_is_completed_staff_access({"tenant_id": 1}))
        self.assertTrue(
            payload_is_completed_staff_access({"tenant_id": 1, "type": "access"})
        )

    def test_pending_and_other_types_rejected(self) -> None:
        self.assertFalse(
            payload_is_completed_staff_access({"tenant_id": 1, "type": "otp_pending"})
        )
        self.assertFalse(
            payload_is_completed_staff_access(
                {"tenant_id": 1, "type": "customer_otp_pending"}
            )
        )
        self.assertFalse(
            payload_is_completed_staff_access({"tenant_id": 1, "type": "customer"})
        )
        self.assertFalse(
            payload_is_completed_staff_access({"tenant_id": 1, "type": "refresh"})
        )

    def test_token_version_claim_does_not_bypass_type_check(self) -> None:
        self.assertFalse(
            payload_is_completed_staff_access(
                {"tenant_id": 1, "type": "otp_pending", "token_version": 0}
            )
        )
        self.assertTrue(
            payload_is_completed_staff_access(
                {"tenant_id": 1, "type": "access", "token_version": 3}
            )
        )


if __name__ == "__main__":
    unittest.main()
