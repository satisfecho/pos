"""Platform activation + daily usage notifications (#600)."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import platform_activation as act_svc


def _platform_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": None,
        "provider_id": None,
        "token_version": user.token_version,
        "is_platform_operator": True,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestPlatformActivationHelpers(unittest.TestCase):
    def test_normalize_send_time(self):
        self.assertEqual(act_svc.normalize_send_time(None), "08:00")
        self.assertEqual(act_svc.normalize_send_time("9:05"), "09:05")
        self.assertEqual(act_svc.normalize_send_time("bogus"), "08:00")

    def test_parse_notify_emails_skips_example_com(self):
        emails = act_svc.parse_notify_emails(
            "ops@amvara.de, bad@example.com, ops@amvara.de ; team@amvara.de"
        )
        self.assertEqual(emails, ["ops@amvara.de", "team@amvara.de"])

    def test_should_send_daily_summary_defaults_off(self):
        row = models.PlatformActivationSettings(id=1, enabled=False)
        now = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
        self.assertFalse(act_svc.should_send_daily_summary(row, now))

    def test_should_send_daily_summary_idempotent(self):
        row = models.PlatformActivationSettings(
            id=1,
            enabled=True,
            daily_summary_enabled=True,
            daily_summary_send_time="08:00",
        )
        # 10:00 Madrid (CET = UTC+1 in December? actually CET winter = UTC+1)
        now = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
        self.assertTrue(act_svc.should_send_daily_summary(row, now))
        row.daily_summary_last_sent_on = date(2026, 12, 13)
        self.assertFalse(act_svc.should_send_daily_summary(row, now))


class TestPlatformActivationDb(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="Activation Cafe", timezone="Europe/Madrid")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant = tenant

        settings = act_svc.get_or_create_settings(self.session)
        settings.enabled = True
        settings.event_first_menu_item = True
        settings.notify_emails = "platform-ops@amvara.de"
        self.session.add(settings)
        self.session.commit()

    def test_claim_first_menu_idempotent(self):
        product = models.Product(
            name="Burger",
            price_cents=1000,
            tenant_id=self.tenant.id,
        )
        self.session.add(product)
        self.session.commit()

        claimed = act_svc.claim_activation_event(
            self.session, int(self.tenant.id), act_svc.EVENT_FIRST_MENU_ITEM
        )
        self.assertTrue(claimed)
        claimed_again = act_svc.claim_activation_event(
            self.session, int(self.tenant.id), act_svc.EVENT_FIRST_MENU_ITEM
        )
        self.assertFalse(claimed_again)

        product2 = models.Product(
            name="Fries",
            price_cents=500,
            tenant_id=self.tenant.id,
        )
        self.session.add(product2)
        self.session.commit()
        claimed_third = act_svc.claim_activation_event(
            self.session, int(self.tenant.id), act_svc.EVENT_FIRST_MENU_ITEM
        )
        self.assertFalse(claimed_third)

    def test_disabled_master_skips_claim(self):
        settings = act_svc.get_or_create_settings(self.session)
        settings.enabled = False
        self.session.add(settings)
        self.session.commit()

        product = models.Product(
            name="Soup",
            price_cents=800,
            tenant_id=self.tenant.id,
        )
        self.session.add(product)
        self.session.commit()
        self.assertFalse(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_FIRST_MENU_ITEM
            )
        )

    def test_recipient_emails_include_primary(self):
        settings = act_svc.get_or_create_settings(self.session)
        settings.notify_emails = "extra@amvara.de"
        with patch(
            "app.platform_activation.platform_operator_notify_email",
            return_value="primary@amvara.de",
        ):
            emails = act_svc.recipient_emails(settings)
        self.assertEqual(emails[0], "primary@amvara.de")
        self.assertIn("extra@amvara.de", emails)

    def test_settings_api_roundtrip(self):
        operator = models.User(
            email="platform-act-op@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Ops",
            role=models.UserRole.platform_operator,
            tenant_id=None,
            provider_id=None,
            email_verified=True,
        )
        self.session.add(operator)
        self.session.commit()
        self.session.refresh(operator)

        headers = _platform_headers(operator)
        r = self.client.get(
            "/platform/activation-notifications/settings", headers=headers
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIn("enabled", body)

        r2 = self.client.put(
            "/platform/activation-notifications/settings",
            headers=headers,
            json={
                "enabled": True,
                "daily_summary_enabled": True,
                "daily_summary_send_time": "09:30",
                "notify_emails": "ops2@amvara.de, bad@example.com",
            },
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        data = r2.json()
        self.assertTrue(data["enabled"])
        self.assertTrue(data["daily_summary_enabled"])
        self.assertEqual(data["daily_summary_send_time"], "09:30")
        self.assertEqual(data["notify_emails"], "ops2@amvara.de")


if __name__ == "__main__":
    unittest.main()
