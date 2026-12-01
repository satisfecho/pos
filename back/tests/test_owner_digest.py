"""Daily owner digest email (#464)."""

from __future__ import annotations

import asyncio
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import owner_digest as digest_svc


class TestOwnerDigestHelpers(unittest.TestCase):
    def test_normalize_send_time(self):
        self.assertEqual(digest_svc.normalize_send_time(None), "07:00")
        self.assertEqual(digest_svc.normalize_send_time("7:30"), "07:30")
        self.assertEqual(digest_svc.normalize_send_time("bogus"), "07:00")
        self.assertEqual(digest_svc.normalize_send_time("23:59"), "23:59")

    def test_parse_extra_emails_skips_example_com(self):
        emails = digest_svc.parse_extra_emails(
            "owner2@amvara.de, bad@example.com, owner2@amvara.de ; acct@amvara.de"
        )
        self.assertEqual(emails, ["owner2@amvara.de", "acct@amvara.de"])

    def test_should_send_idempotent(self):
        tenant = models.Tenant(
            name="Cafe",
            timezone="Europe/Madrid",
            daily_owner_digest_enabled=True,
            daily_owner_digest_send_time="07:00",
        )
        # 10:00 Madrid (CET = UTC+1)
        now = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
        self.assertTrue(digest_svc.should_send_today(tenant, now))
        tenant.daily_owner_digest_last_sent_on = date(2026, 11, 30)
        self.assertFalse(digest_svc.should_send_today(tenant, now))

    def test_should_send_before_time(self):
        tenant = models.Tenant(
            name="Cafe",
            timezone="Europe/Madrid",
            daily_owner_digest_enabled=True,
            daily_owner_digest_send_time="07:00",
        )
        now = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)  # 06:00 CET
        self.assertFalse(digest_svc.should_send_today(tenant, now))

    def test_disabled_default(self):
        tenant = models.Tenant(name="Cafe", daily_owner_digest_enabled=False)
        now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
        self.assertFalse(digest_svc.should_send_today(tenant, now))


class TestOwnerDigestDb(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(
            name="Digest Ops Cafe",
            timezone="Europe/Madrid",
            daily_owner_digest_enabled=True,
            daily_owner_digest_send_time="07:00",
            daily_owner_digest_include_unpaid=True,
            daily_owner_digest_include_low_stock=True,
            smtp_user="digest@amvara.de",
            smtp_password="secret",
            email_from="digest@amvara.de",
        )
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant = tenant

        self.owner = models.User(
            email="digest-ops-owner@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
            email_verified=True,
        )
        self.wait = models.User(
            email="digest-ops-waiter@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Waiter",
            tenant_id=tenant.id,
            role=models.UserRole.waiter,
            email_verified=True,
        )
        self.unverified = models.User(
            email="digest-ops-admin-unverified@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Admin",
            tenant_id=tenant.id,
            role=models.UserRole.admin,
            email_verified=False,
        )
        self.session.add(self.owner)
        self.session.add(self.wait)
        self.session.add(self.unverified)
        self.session.commit()

    def test_recipients_owner_admin_verified_only(self):
        self.tenant.daily_owner_digest_extra_emails = "extra-digest@amvara.de"
        self.session.add(self.tenant)
        self.session.commit()
        emails = digest_svc.recipient_emails(self.session, self.tenant)
        self.assertIn("digest-ops-owner@amvara.de", emails)
        self.assertIn("extra-digest@amvara.de", emails)
        self.assertNotIn("digest-ops-waiter@amvara.de", emails)
        self.assertNotIn("digest-ops-admin-unverified@amvara.de", emails)

    def test_settings_roundtrip(self):
        token = security.create_access_token(
            {
                "sub": self.owner.email,
                "tenant_id": self.tenant.id,
                "token_version": self.owner.token_version,
            },
            expires_delta=timedelta(minutes=30),
        )
        headers = {"Authorization": f"Bearer {token}"}
        r = self.client.get("/tenant/settings", headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json().get("daily_owner_digest_enabled"))

        r = self.client.put(
            "/tenant/settings",
            headers=headers,
            json={
                "daily_owner_digest_enabled": False,
                "daily_owner_digest_send_time": "08:15",
                "daily_owner_digest_include_unpaid": False,
                "daily_owner_digest_include_low_stock": True,
                "daily_owner_digest_extra_emails": "ops@amvara.de",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertFalse(body["daily_owner_digest_enabled"])
        self.assertEqual(body["daily_owner_digest_send_time"], "08:15")
        self.assertFalse(body["daily_owner_digest_include_unpaid"])
        self.assertEqual(body["daily_owner_digest_extra_emails"], "ops@amvara.de")

    def test_payload_and_render(self):
        floor = models.Floor(tenant_id=self.tenant.id, name="Main")
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T01",
            seat_count=4,
        )
        self.session.add(table)
        product = models.Product(
            tenant_id=self.tenant.id,
            name="Coffee",
            price_cents=250,
            stock_alert_enabled=True,
            stock_qty=1,
            stock_alert_level=2,
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(table)
        self.session.refresh(product)

        yesterday = date(2026, 11, 29)
        paid_at = datetime(2026, 11, 29, 14, 0, tzinfo=timezone.utc)
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=table.id,
            status=models.OrderStatus.paid,
            paid_at=paid_at,
            order_channel=models.OrderChannel.table,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name="Coffee",
            quantity=2,
            price_cents=250,
            status=models.OrderItemStatus.delivered,
        )
        self.session.add(item)

        unpaid = models.Order(
            tenant_id=self.tenant.id,
            table_id=table.id,
            status=models.OrderStatus.pending,
            notes="Guest [offline-card-intent] waiting",
            order_channel=models.OrderChannel.table,
        )
        self.session.add(unpaid)
        self.session.commit()

        payload = digest_svc.build_digest_payload(
            self.session, self.tenant, report_day=yesterday
        )
        self.assertEqual(payload.report_day, yesterday)
        self.assertGreaterEqual(payload.total_orders, 1)
        self.assertGreaterEqual(payload.total_revenue_cents, 500)
        self.assertGreaterEqual(payload.unpaid_count, 1)
        self.assertGreaterEqual(payload.unpaid_deferred_card_count, 1)
        self.assertTrue(any(name == "Coffee" for name, _, _ in payload.low_stock))

        subject, html, text = digest_svc.render_digest_email(
            self.tenant,
            payload,
            include_unpaid=True,
            include_low_stock=True,
        )
        self.assertIn("daily digest", subject.lower())
        self.assertIn("Paid sales", text)
        self.assertIn("Channels:", text)
        self.assertIn("unpaid", text.lower())
        self.assertIn("Low stock", text)
        self.assertIn("Paid sales", html)

    @patch("app.email_service.smtp_credentials_configured", return_value=False)
    def test_smtp_skip_no_stamp(self, _mock_smtp):
        from app.owner_digest_worker import _send_tenant_digest

        ok = asyncio.run(_send_tenant_digest(self.session, self.tenant))
        self.assertFalse(ok)
        self.session.refresh(self.tenant)
        self.assertIsNone(self.tenant.daily_owner_digest_last_sent_on)


if __name__ == "__main__":
    unittest.main()
