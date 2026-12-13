"""SMS marketing win-back: Twilio config, eligibility, unsubscribe (#592)."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

_back_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _back_dir not in sys.path:
    sys.path.insert(0, _back_dir)
_repo_root = os.path.dirname(_back_dir)
if _repo_root and os.path.basename(_back_dir) == "back" and _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from pg_client_mixin import PgClientTestCase

from app import models, settings, sms_marketing, sms_service
from app.whatsapp_credentials import encrypt_whatsapp_auth_token


class TestSmsServiceConfig(unittest.TestCase):
    def setUp(self) -> None:
        self._plat = (
            settings.settings.twilio_account_sid,
            settings.settings.twilio_auth_token,
            settings.settings.twilio_sms_from,
        )
        settings.settings.twilio_account_sid = "ACplatform"
        settings.settings.twilio_auth_token = "platform-token"
        settings.settings.twilio_sms_from = "+14155552671"

    def tearDown(self) -> None:
        (
            settings.settings.twilio_account_sid,
            settings.settings.twilio_auth_token,
            settings.settings.twilio_sms_from,
        ) = self._plat

    def test_platform_sms_config(self):
        cfg = sms_service.resolve_twilio_sms_config(None)
        self.assertIsNotNone(cfg)
        assert cfg is not None
        self.assertEqual(cfg.from_number, "+14155552671")
        self.assertEqual(cfg.account_sid, "ACplatform")

    def test_missing_sms_from_not_configured(self):
        settings.settings.twilio_sms_from = ""
        self.assertIsNone(sms_service.resolve_twilio_sms_config(None))

    def test_tenant_from_overrides_platform(self):
        tenant = models.Tenant(
            name="T",
            sms_twilio_from="+34911111222",
            whatsapp_twilio_account_sid="ACtenant",
            whatsapp_twilio_auth_token_encrypted=encrypt_whatsapp_auth_token("tenant-token"),
        )
        cfg = sms_service.resolve_twilio_sms_config(tenant)
        self.assertIsNotNone(cfg)
        assert cfg is not None
        self.assertEqual(cfg.from_number, "+34911111222")
        self.assertEqual(cfg.account_sid, "ACtenant")

    def test_win_back_body_includes_unsub(self):
        body = sms_service.win_back_sms_body(
            "Pat", "Demo Bistro", unsubscribe_url="https://app.test/public/sms-marketing/unsubscribe/tok"
        )
        self.assertIn("Pat", body)
        self.assertIn("Demo Bistro", body)
        self.assertIn("unsubscribe/tok", body)


class TestSmsWinBackEligibility(unittest.TestCase):
    def test_clamp_days(self):
        self.assertEqual(sms_marketing.clamp_win_back_days(60), 60)
        self.assertEqual(sms_marketing.clamp_win_back_days(5), 14)
        self.assertEqual(sms_marketing.clamp_win_back_days(999), 365)

    def test_due_after_idle(self):
        contact = models.SmsMarketingContact(
            tenant_id=1,
            phone_e164="+34600111222",
            opted_in=True,
            unsubscribe_token="tok",
        )
        last = date(2026, 10, 1)
        today = date(2026, 12, 13)
        self.assertTrue(
            sms_marketing.is_due_for_win_back(
                last_visit=last, win_back_days=60, contact=contact, today=today
            )
        )

    def test_not_due_when_recent(self):
        contact = models.SmsMarketingContact(
            tenant_id=1,
            phone_e164="+34600111222",
            opted_in=True,
            unsubscribe_token="tok",
        )
        last = date(2026, 12, 1)
        today = date(2026, 12, 13)
        self.assertFalse(
            sms_marketing.is_due_for_win_back(
                last_visit=last, win_back_days=60, contact=contact, today=today
            )
        )

    def test_not_due_when_already_sent_since_visit(self):
        contact = models.SmsMarketingContact(
            tenant_id=1,
            phone_e164="+34600111222",
            opted_in=True,
            unsubscribe_token="tok",
            last_win_back_sent_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        )
        last = date(2026, 10, 1)
        today = date(2026, 12, 13)
        self.assertFalse(
            sms_marketing.is_due_for_win_back(
                last_visit=last, win_back_days=60, contact=contact, today=today
            )
        )

    def test_not_due_without_visit(self):
        contact = models.SmsMarketingContact(
            tenant_id=1,
            phone_e164="+34600111222",
            opted_in=True,
            unsubscribe_token="tok",
        )
        self.assertFalse(
            sms_marketing.is_due_for_win_back(
                last_visit=None, win_back_days=60, contact=contact
            )
        )


class TestSmsMarketingConsentDb(PgClientTestCase):
    def test_upsert_and_unsubscribe(self):
        from sqlmodel import select

        tenant = self.session.exec(select(models.Tenant).where(models.Tenant.id == 1)).first()
        if tenant is None:
            self.skipTest("tenant 1 missing")
        contact = sms_marketing.upsert_opt_in(
            self.session,
            tenant_id=1,
            phone="+34600999888",
            display_name="SMS Test Guest",
            default_country="ES",
            commit=True,
        )
        self.assertIsNotNone(contact)
        assert contact is not None
        self.assertTrue(contact.opted_in)
        token = contact.unsubscribe_token
        self.assertTrue(token)

        ok = sms_marketing.apply_unsubscribe(self.session, token)
        self.assertTrue(ok)
        self.session.refresh(contact)
        self.assertFalse(contact.opted_in)

    @patch("app.sms_service.requests.post")
    def test_send_sms_posts_twilio(self, mock_post: MagicMock):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.text = "ok"
        mock_post.return_value = mock_resp
        settings.settings.twilio_account_sid = "ACtest"
        settings.settings.twilio_auth_token = "tok"
        settings.settings.twilio_sms_from = "+14155552671"
        ok = sms_service.send_sms(
            "+34600111222",
            "Hello from test",
            default_country="ES",
            tenant=None,
            log_label="test",
        )
        self.assertTrue(ok)
        self.assertTrue(mock_post.called)


if __name__ == "__main__":
    unittest.main()
