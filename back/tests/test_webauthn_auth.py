"""WebAuthn / passkeys helpers and ceremony endpoints (#517)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app import security, webauthn_auth as wa


class TestUnusablePassword(unittest.TestCase):
    def test_unusable_never_verifies(self):
        hashed = security.make_unusable_password()
        self.assertTrue(hashed.startswith(security.UNUSABLE_PASSWORD_PREFIX))
        self.assertFalse(security.is_password_usable(hashed))
        self.assertFalse(security.verify_password("any-password-here", hashed))

    def test_normal_password_still_works(self):
        hashed = security.get_password_hash("secretpass1")
        self.assertTrue(security.is_password_usable(hashed))
        self.assertTrue(security.verify_password("secretpass1", hashed))
        self.assertFalse(security.verify_password("wrong", hashed))


class TestWebAuthnRpConfig(unittest.TestCase):
    def setUp(self):
        wa.clear_memory_challenges()

    def tearDown(self):
        wa.clear_memory_challenges()

    def test_resolve_origin_allowlist(self):
        with patch.object(
            wa.settings,
            "cors_origins",
            "http://127.0.0.1:4202,http://localhost:4202",
        ):
            with patch.object(wa.settings, "webauthn_origins", ""):
                origin = wa.resolve_origin("http://127.0.0.1:4202")
                self.assertEqual(origin, "http://127.0.0.1:4202")
                self.assertEqual(wa.resolve_rp_id(origin), "127.0.0.1")
                with self.assertRaises(ValueError):
                    wa.resolve_origin("https://evil.example")

    def test_fixed_rp_id(self):
        with patch.object(wa.settings, "webauthn_rp_id", "satisfecho.de"):
            self.assertEqual(
                wa.resolve_rp_id("https://satisfecho.de"),
                "satisfecho.de",
            )

    def test_challenge_roundtrip_memory(self):
        with patch.object(wa, "_redis", return_value=None):
            cid = wa.store_challenge({"type": "login", "email": "a@amvara.de"})
            data = wa.pop_challenge(cid)
            self.assertEqual(data["type"], "login")
            self.assertIsNone(wa.pop_challenge(cid))

    def test_registration_options_shape(self):
        options_json, challenge = wa.registration_options_json(
            rp_id="localhost",
            user_id=42,
            user_name="owner@amvara.de",
            user_display_name="Owner",
        )
        data = json.loads(options_json)
        self.assertEqual(data["rp"]["id"], "localhost")
        self.assertIn("challenge", data)
        self.assertTrue(isinstance(challenge, (bytes, bytearray)))
        self.assertEqual(len(wa.user_handle_bytes(42)), 8)


class TestWebAuthnConfigEndpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
            from app.main import app

            cls.client = TestClient(app)
        except Exception as e:
            cls.client = None
            cls._skip_reason = str(e)

    def test_config_endpoint(self):
        if self.client is None:
            self.skipTest(f"app not loadable: {getattr(self, '_skip_reason', '')}")
        r = self.client.get("/webauthn/config")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("enabled", body)
        self.assertIn("rp_name", body)

    def test_login_options_requires_origin(self):
        if self.client is None:
            self.skipTest(f"app not loadable: {getattr(self, '_skip_reason', '')}")
        r = self.client.post(
            "/webauthn/login/options",
            json={"email": "nobody@amvara.de"},
        )
        self.assertEqual(r.status_code, 400)

    def test_login_options_with_origin(self):
        if self.client is None:
            self.skipTest(f"app not loadable: {getattr(self, '_skip_reason', '')}")
        with patch.object(wa, "_redis", return_value=None):
            with patch.object(
                wa.settings,
                "webauthn_origins",
                "http://127.0.0.1:4202,http://localhost:4202",
            ):
                with patch.object(wa.settings, "webauthn_rp_id", ""):
                    r = self.client.post(
                        "/webauthn/login/options",
                        json={"email": "nobody@amvara.de"},
                        headers={"Origin": "http://127.0.0.1:4202"},
                    )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIn("challenge_id", body)
        self.assertIn("publicKey", body)
        self.assertFalse(body.get("has_credentials"))


if __name__ == "__main__":
    unittest.main()
