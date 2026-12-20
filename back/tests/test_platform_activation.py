"""Platform activation + daily usage notifications (#600)."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from sqlmodel import select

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
        settings.event_three_login_days = True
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

    def test_activation_email_includes_owner_contact_and_usage(self):
        owner = models.User(
            email="owner.activation@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Ada Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
            email_verified=True,
        )
        self.session.add(owner)
        self.session.add(
            models.Product(
                name="Paella",
                price_cents=1200,
                tenant_id=self.tenant.id,
            )
        )
        self.session.add(
            models.Product(
                name="Salad",
                price_cents=600,
                tenant_id=self.tenant.id,
            )
        )
        self.tenant.public_slug = "activation-cafe-test"
        self.tenant.phone = "+34911111111"
        self.session.add(self.tenant)
        self.session.commit()
        self.session.add(
            models.LoginEvent(
                user_id=owner.id,
                role=models.UserRole.owner,
                tenant_id=self.tenant.id,
                login_scope="staff",
            )
        )
        self.session.add(
            models.LoginEvent(
                user_id=owner.id,
                role=models.UserRole.owner,
                tenant_id=self.tenant.id,
                login_scope="staff",
            )
        )
        self.session.commit()

        details = act_svc.load_activation_tenant_details(self.session, self.tenant)
        self.assertEqual(details.owner_email, "owner.activation@amvara.de")
        self.assertEqual(details.menu_item_count, 2)
        self.assertEqual(details.login_count, 2)
        self.assertEqual(details.public_slug, "activation-cafe-test")

        subject, html_body, text_body = act_svc.render_activation_email(
            tenant=self.tenant,
            event_key=act_svc.EVENT_FIRST_QR_MENU,
            details=details,
        )
        self.assertIn("First public menu / QR slug published", subject)
        self.assertIn("owner.activation@amvara.de", html_body)
        self.assertIn("owner.activation@amvara.de", text_body)
        self.assertIn("Menu items: 2", text_body)
        self.assertIn("Staff logins (total): 2", text_body)
        self.assertIn("Registered:", text_body)
        self.assertIn("Public menu slug: activation-cafe-test", text_body)
        self.assertIn("+34911111111", text_body)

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
        self.assertIn("event_three_login_days", body)

        r2 = self.client.put(
            "/platform/activation-notifications/settings",
            headers=headers,
            json={
                "enabled": True,
                "daily_summary_enabled": True,
                "daily_summary_send_time": "09:30",
                "notify_emails": "ops2@amvara.de, bad@example.com",
                "event_three_login_days": False,
            },
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        data = r2.json()
        self.assertTrue(data["enabled"])
        self.assertTrue(data["daily_summary_enabled"])
        self.assertEqual(data["daily_summary_send_time"], "09:30")
        self.assertEqual(data["notify_emails"], "ops2@amvara.de")
        self.assertFalse(data["event_three_login_days"])

    def _add_login(self, when: datetime) -> None:
        self.session.add(
            models.LoginEvent(
                tenant_id=self.tenant.id,
                role=models.UserRole.owner,
                login_scope="tenant",
                logged_in_at=when,
            )
        )
        self.session.commit()

    def test_three_login_days_two_days_do_not_fire(self):
        self._add_login(datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(
            act_svc.distinct_staff_login_days(self.session, int(self.tenant.id)), 2
        )
        self.assertFalse(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_THREE_LOGIN_DAYS
            )
        )

    def test_three_login_days_same_day_repeats_do_not_fire(self):
        self._add_login(datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc))
        self.assertEqual(
            act_svc.distinct_staff_login_days(self.session, int(self.tenant.id)), 1
        )
        self.assertFalse(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_THREE_LOGIN_DAYS
            )
        )

    def test_three_login_days_fires_once(self):
        self._add_login(datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc))
        self.assertTrue(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_THREE_LOGIN_DAYS
            )
        )
        self.assertFalse(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_THREE_LOGIN_DAYS
            )
        )
        self._add_login(datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc))
        self.assertFalse(
            act_svc.claim_activation_event(
                self.session, int(self.tenant.id), act_svc.EVENT_THREE_LOGIN_DAYS
            )
        )

        subject, _html, text_body = act_svc.render_activation_email(
            tenant=self.tenant,
            event_key=act_svc.EVENT_THREE_LOGIN_DAYS,
            session=self.session,
        )
        self.assertIn("Staff logged in on 3 different days", subject)
        self.assertIn("Staff logged in on 3 different days", text_body)

    def test_three_login_days_uses_madrid_calendar(self):
        # 23:30 UTC on 10 Dec is already 11 Dec in Europe/Madrid (CET, UTC+1).
        self._add_login(datetime(2026, 12, 10, 22, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 10, 23, 30, tzinfo=timezone.utc))
        self.assertEqual(
            act_svc.distinct_staff_login_days(self.session, int(self.tenant.id)), 2
        )

    def test_worker_scan_claims_three_login_days(self):
        self._add_login(datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc))
        self._add_login(datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc))
        claimed_n = act_svc.claim_ready_three_login_day_events(self.session)
        self.assertGreaterEqual(claimed_n, 1)
        marker = self.session.exec(
            select(models.PlatformTenantActivationEvent).where(
                models.PlatformTenantActivationEvent.tenant_id == self.tenant.id,
                models.PlatformTenantActivationEvent.event_key
                == act_svc.EVENT_THREE_LOGIN_DAYS,
            )
        ).first()
        self.assertIsNotNone(marker)
        self.assertEqual(
            act_svc.claim_ready_three_login_day_events(self.session), 0
        )


if __name__ == "__main__":
    unittest.main()
