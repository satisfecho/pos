"""Unit tests for ws-bridge SECRET_KEY resolution (#532).

Run from repo root (no Docker required):
  python3 ws-bridge/test_secret_key.py
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

_WS = Path(__file__).resolve().parent
if str(_WS) not in sys.path:
    sys.path.insert(0, str(_WS))

from secret_key import (  # noqa: E402
    assert_secret_key_allowed,
    is_placeholder_secret,
    resolve_secret_key,
)


class SecretKeyResolutionTests(unittest.TestCase):
    def test_placeholder_helper(self) -> None:
        self.assertTrue(is_placeholder_secret("CHANGE_THIS_IN_PRODUCTION"))
        self.assertTrue(
            is_placeholder_secret("CHANGE_THIS_TO_A_RANDOM_SECRET_KEY_IN_PRODUCTION")
        )
        self.assertFalse(is_placeholder_secret("real-shared-secret-key"))

    def test_prefers_non_placeholder_env(self) -> None:
        self.assertEqual(
            resolve_secret_key(
                env_value="env-real-secret",
                file_value="CHANGE_THIS_TO_A_RANDOM_SECRET_KEY_IN_PRODUCTION",
            ),
            "env-real-secret",
        )

    def test_falls_back_to_file_when_env_placeholder(self) -> None:
        self.assertEqual(
            resolve_secret_key(
                env_value="CHANGE_THIS_IN_PRODUCTION",
                file_value="file-real-secret-from-config-env",
            ),
            "file-real-secret-from-config-env",
        )

    def test_production_rejects_placeholder(self) -> None:
        prev = os.environ.get("PRODUCTION")
        os.environ["PRODUCTION"] = "true"
        try:
            with self.assertRaises(SystemExit):
                assert_secret_key_allowed(
                    "CHANGE_THIS_TO_A_RANDOM_SECRET_KEY_IN_PRODUCTION"
                )
        finally:
            if prev is None:
                os.environ.pop("PRODUCTION", None)
            else:
                os.environ["PRODUCTION"] = prev


if __name__ == "__main__":
    unittest.main()
