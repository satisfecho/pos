"""WhatsApp reservation reminders: ContentSid, tenant Twilio fallback, view/cancel URL (#598)."""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

_back_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _back_dir not in sys.path:
    sys.path.insert(0, _back_dir)
_repo_root = os.path.dirname(_back_dir)
if _repo_root and os.path.basename(_back_dir) == "back" and _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from pg_client_mixin import PgClientTestCase

from app import models, security, settings, whatsapp_service
from app.whatsapp_credentials import decrypt_whatsapp_auth_token
from datetime import timedelta


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestWhatsAppReminderPayload(unittest.TestCase):
    def setUp(self) -> None:
        self._plat = (
            settings.settings.twilio_account_sid,
            settings.settings.twilio_auth_token,
            settings.settings.twilio_whatsapp_from,
            settings.settings.twilio_whatsapp_content_sid,
        )
        settings.settings.twilio_account_sid = "ACplatform"
        settings.settings.twilio_auth_token = "platform-token"
        settings.settings.twilio_whatsapp_from = "+14155238886"
        settings.settings.twilio_whatsapp_content_sid = ""

    def tearDown(self) -> None:
        (
            settings.settings.twilio_account_sid,
            settings.settings.twilio_auth_token,
            settings.settings.twilio_whatsapp_from,
            settings.settings.twilio_whatsapp_content_sid,
        ) = self._plat

    def test_body_includes_view_url(self):
        body = whatsapp_service.reservation_reminder_whatsapp_body(
            "Pat",
            "Demo Bistro",
            "2026-12-20",
            "20:00",
            2,
            view_url="https://app.test/reservation?token=abc",
        )
        self.assertIn("View or change your reservation online", body)
        self.assertIn("https://app.test/reservation?token=abc", body)
        self.assertIn("Pat", body)

    def test_plain_body_payload_when_no_content_sid(self):
        cfg = whatsapp_service.resolve_twilio_whatsapp_config(None)
        self.assertIsNotNone(cfg)
        assert cfg is not None
        data = whatsapp_service.build_reservation_reminder_twilio_data(
            cfg,
            "+34600111222",
            "Pat",
            "Demo Bistro",
            "2026-12-20",
            "20:00",
            2,
            view_url="https://app.test/reservation?token=abc",
        )
        self.assertNotIn("ContentSid", data)
        self.assertIn("Body", data)
        self.assertIn("token=abc", data["Body"])
        self.assertEqual(data["From"], "whatsapp:+14155238886")
        self.assertEqual(data["To"], "whatsapp:+34600111222")

    def test_content_sid_from_env_not_body(self):
        settings.settings.twilio_whatsapp_content_sid = "HXtemplateenv"
        cfg = whatsapp_service.resolve_twilio_whatsapp_config(None)
        assert cfg is not None
        data = whatsapp_service.build_reservation_reminder_twilio_data(
            cfg,
            "+34600111222",
            "Pat",
            "Demo Bistro",
            "2026-12-20",
            "20:00",
            4,
            view_url="https://app.test/reservation?token=zz",
        )
        self.assertEqual(data["ContentSid"], "HXtemplateenv")
        self.assertNotIn("Body", data)
        vars_ = json.loads(data["ContentVariables"])
        self.assertEqual(vars_["1"], "Pat")
        self.assertEqual(vars_["2"], "Demo Bistro")
        self.assertEqual(vars_["3"], "2026-12-20")
        self.assertEqual(vars_["4"], "20:00")
        self.assertEqual(vars_["5"], "4")
        self.assertEqual(vars_["6"], "https://app.test/reservation?token=zz")

    def test_tenant_content_sid_overrides_env(self):
        settings.settings.twilio_whatsapp_content_sid = "HXenv"
        tenant = models.Tenant(name="T", whatsapp_content_sid="HXtenant")
        cfg = whatsapp_service.resolve_twilio_whatsapp_config(tenant)
        assert cfg is not None
        self.assertEqual(cfg.content_sid, "HXtenant")
        self.assertEqual(cfg.account_sid, "ACplatform")

    def test_tenant_creds_override_platform(self):
        from app.whatsapp_credentials import encrypt_whatsapp_auth_token

        tenant = models.Tenant(
            name="T",
            whatsapp_twilio_account_sid="ACtenant",
            whatsapp_twilio_from="+34911000000",
            whatsapp_twilio_auth_token_encrypted=encrypt_whatsapp_auth_token("tenant-secret"),
        )
        cfg = whatsapp_service.resolve_twilio_whatsapp_config(tenant)
        assert cfg is not None
        self.assertEqual(cfg.account_sid, "ACtenant")
        self.assertEqual(cfg.auth_token, "tenant-secret")
        self.assertEqual(cfg.from_number, "whatsapp:+34911000000")

    def test_partial_tenant_creds_fall_back_to_platform(self):
        tenant = models.Tenant(name="T", whatsapp_twilio_account_sid="ACtenant")
        cfg = whatsapp_service.resolve_twilio_whatsapp_config(tenant)
        assert cfg is not None
        self.assertEqual(cfg.account_sid, "ACplatform")

    def test_unconfigured_when_platform_empty_and_no_tenant(self):
        settings.settings.twilio_account_sid = ""
        settings.settings.twilio_auth_token = ""
        settings.settings.twilio_whatsapp_from = ""
        self.assertFalse(whatsapp_service.is_whatsapp_configured(None))

    def test_send_does_not_hit_network_when_mocked(self):
        with patch.object(whatsapp_service.requests, "post") as post:
            post.return_value.status_code = 201
            post.return_value.text = "{}"
            ok = whatsapp_service.send_reservation_reminder_whatsapp(
                to_phone="+34600111222",
                customer_name="Pat",
                reservation_date="2026-12-20",
                reservation_time="20:00",
                party_size=2,
                tenant_name="Demo",
                view_url="https://app.test/reservation?token=abc",
            )
        self.assertTrue(ok)
        self.assertTrue(post.called)
        _args, kwargs = post.call_args
        self.assertIn("token=abc", kwargs["data"]["Body"])
        self.assertNotEqual(kwargs["auth"][1], "")


class TestWhatsAppTenantSettingsApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="WA Settings")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id
        self.admin = models.User(
            email="wa-admin@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Admin",
            tenant_id=self.tenant_id,
            role=models.UserRole.admin,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

    def test_put_encrypts_token_and_get_does_not_leak(self):
        ah = _bearer_headers(self.admin)
        r = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={
                "whatsapp_content_sid": "HXabc",
                "whatsapp_twilio_account_sid": "ACtenant",
                "whatsapp_twilio_from": "+34911000000",
                "whatsapp_twilio_auth_token": "super-secret-token",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("whatsapp_content_sid"), "HXabc")
        self.assertEqual(body.get("whatsapp_twilio_account_sid"), "ACtenant")
        self.assertTrue(body.get("whatsapp_twilio_auth_token_set"))
        self.assertNotIn("whatsapp_twilio_auth_token_encrypted", body)
        self.assertNotIn("super-secret-token", json.dumps(body))
        self.assertIsNone(body.get("whatsapp_twilio_auth_token"))

        t = self.session.get(models.Tenant, self.tenant_id)
        self.assertIsNotNone(t)
        assert t is not None
        self.assertNotEqual(t.whatsapp_twilio_auth_token_encrypted, "super-secret-token")
        self.assertEqual(decrypt_whatsapp_auth_token(t.whatsapp_twilio_auth_token_encrypted), "super-secret-token")

        g = self.client.get("/tenant/settings", headers=ah)
        self.assertEqual(g.status_code, 200, g.text)
        gbody = g.json()
        self.assertTrue(gbody.get("whatsapp_twilio_auth_token_set"))
        self.assertNotIn("whatsapp_twilio_auth_token_encrypted", gbody)
        self.assertNotIn("super-secret-token", json.dumps(gbody))


if __name__ == "__main__":
    unittest.main()
