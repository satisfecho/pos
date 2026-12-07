"""Staff POST /orders/{id}/invoice-email (#549)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from pg_client_mixin import PgClientTestCase

from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestOrderInvoiceEmail(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        self.owner_email = f"inv-owner-{suffix}@amvara.de"
        tenant = models.Tenant(
            name="Invoice Email Co",
            smtp_host="smtp.test.local",
            smtp_port=587,
            smtp_use_tls=True,
            smtp_user="smtp@test.local",
            smtp_password="secret",
            email_from="smtp@test.local",
            fiscal_mode="off",
        )
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id

        self.owner = models.User(
            email=self.owner_email,
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant_id,
            role=models.UserRole.owner,
        )
        self.waiter = models.User(
            email=f"inv-waiter-{suffix}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Waiter",
            tenant_id=self.tenant_id,
            role=models.UserRole.waiter,
        )
        table = models.Table(
            tenant_id=self.tenant_id,
            name=f"T-inv-{suffix[:4]}",
            seats=4,
            token=f"tok-inv-{suffix}",
        )
        self.session.add(self.owner)
        self.session.add(self.waiter)
        self.session.add(table)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.waiter)
        self.session.refresh(table)
        self.table_id = table.id

        product = models.Product(
            tenant_id=self.tenant_id,
            name=f"Cafe-{suffix}",
            price_cents=250,
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)

        order = models.Order(
            tenant_id=self.tenant_id,
            table_id=self.table_id,
            status=models.OrderStatus.completed,
            invoice_email="guest-pref@amvara.de",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.order_id = order.id
        item = models.OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name="Cafe",
            quantity=2,
            price_cents=250,
            tax_rate_percent=10,
            tax_amount_cents=45,
        )
        self.session.add(item)
        self.session.commit()

    @patch("app.invoice_email.send_order_invoice_email", new_callable=AsyncMock)
    def test_waiter_can_send_invoice_email(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "ralf.roeber@amvara.de"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["to_email"], "ralf.roeber@amvara.de")
        self.assertEqual(body["order_id"], self.order_id)
        self.assertFalse(body["already_sent"])
        self.assertIsNotNone(body.get("sent_at"))
        mock_send.assert_awaited_once()

        order = self.session.get(models.Order, self.order_id)
        self.session.refresh(order)
        self.assertIsNotNone(order.invoice_email_sent_at)
        self.assertEqual(order.invoice_email, "ralf.roeber@amvara.de")

    @patch("app.invoice_email.send_order_invoice_email", new_callable=AsyncMock)
    def test_resend_sets_already_sent_hint(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.owner)
        r1 = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "ralf.roeber@amvara.de"},
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        r2 = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "ralf.roeber@amvara.de"},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertTrue(r2.json()["already_sent"])
        self.assertIsNotNone(r2.json().get("previous_sent_at"))

    def test_invalid_email_422(self):
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "not-an-email"},
        )
        self.assertEqual(r.status_code, 422, r.text)

    def test_missing_smtp_returns_400(self):
        tenant = self.session.get(models.Tenant, self.tenant_id)
        assert tenant is not None
        tenant.smtp_user = None
        tenant.smtp_password = None
        self.session.add(tenant)
        self.session.commit()
        h = _bearer_headers(self.waiter)
        with patch("app.main.email_svc.smtp_credentials_configured", return_value=False):
            r = self.client.post(
                f"/orders/{self.order_id}/invoice-email",
                headers=h,
                json={"to_email": "ralf.roeber@amvara.de"},
            )
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIn("SMTP", r.json().get("detail", ""))

    @patch("app.invoice_email.send_order_invoice_email", new_callable=AsyncMock)
    def test_send_failure_returns_502(self, mock_send: AsyncMock):
        mock_send.return_value = False
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "ralf.roeber@amvara.de"},
        )
        self.assertEqual(r.status_code, 502, r.text)

    @patch("app.invoice_email.send_order_invoice_email", new_callable=AsyncMock)
    def test_links_billing_customer(self, mock_send: AsyncMock):
        mock_send.return_value = True
        bc = models.BillingCustomer(
            tenant_id=self.tenant_id,
            name="ACME",
            company_name="ACME SL",
            tax_id="B12345678",
            email="billing@amvara.de",
        )
        self.session.add(bc)
        self.session.commit()
        self.session.refresh(bc)
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "billing@amvara.de", "billing_customer_id": bc.id},
        )
        self.assertEqual(r.status_code, 200, r.text)
        order = self.session.get(models.Order, self.order_id)
        self.session.refresh(order)
        self.assertEqual(order.billing_customer_id, bc.id)
        html_body = mock_send.await_args.kwargs.get("html_content") or ""
        self.assertIn("ACME", html_body)

    @patch("app.email_service._aiosmtp_send", new_callable=AsyncMock)
    def test_send_survives_session_commit_without_detached_tenant(self, mock_smtp: AsyncMock):
        """Regression #549: real send path after commit must not touch expired Tenant ORM attrs."""
        mock_smtp.return_value = None
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            f"/orders/{self.order_id}/invoice-email",
            headers=h,
            json={"to_email": "ralf.roeber@amvara.de"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["ok"])
        self.assertFalse(body["already_sent"])
        mock_smtp.assert_awaited()
        order = self.session.get(models.Order, self.order_id)
        self.session.refresh(order)
        self.assertIsNotNone(order.invoice_email_sent_at)


if __name__ == "__main__":
    import unittest

    unittest.main()
