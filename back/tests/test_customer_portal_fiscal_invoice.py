"""Customer portal self-serve tax invoices (#584)."""
from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

from app import models, security


class TestCustomerPortalFiscalInvoice(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant_off = models.Tenant(name="Cafe Off", fiscal_mode="off")
        self.tenant_on = models.Tenant(
            name="Cafe Fiscal",
            fiscal_mode="test",
            fiscal_invoice_series="C",
            tax_id="B87654321",
        )
        self.session.add(self.tenant_off)
        self.session.add(self.tenant_on)
        self.session.commit()
        self.session.refresh(self.tenant_off)
        self.session.refresh(self.tenant_on)

        self.customer = models.Customer(
            email="portal-invoice@amvara.de",
            hashed_password=security.get_password_hash("secretpass1"),
            full_name="Portal Guest",
            business_name="Guest SL",
            tax_id="X1234567Z",
            email_verified=True,
        )
        self.session.add(self.customer)
        self.session.commit()
        self.session.refresh(self.customer)

        self.order_off = models.Order(
            tenant_id=self.tenant_off.id,
            status=models.OrderStatus.paid,
            customer_id=self.customer.id,
            paid_at=datetime.now(timezone.utc),
        )
        self.order_on = models.Order(
            tenant_id=self.tenant_on.id,
            status=models.OrderStatus.paid,
            customer_id=self.customer.id,
            paid_at=datetime.now(timezone.utc),
        )
        self.order_pending = models.Order(
            tenant_id=self.tenant_on.id,
            status=models.OrderStatus.pending,
            customer_id=self.customer.id,
        )
        self.session.add(self.order_off)
        self.session.add(self.order_on)
        self.session.add(self.order_pending)
        self.session.commit()
        self.session.refresh(self.order_off)
        self.session.refresh(self.order_on)
        self.session.refresh(self.order_pending)

        product = models.Product(
            name="Portal Dish",
            price_cents=1200,
            tenant_id=self.tenant_on.id,
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)
        self.session.add(
            models.OrderItem(
                order_id=self.order_on.id,
                product_id=product.id,
                product_name=product.name,
                quantity=1,
                price_cents=1200,
                tax_rate_percent=10,
                status=models.OrderItemStatus.delivered,
            )
        )
        self.session.commit()

        token = security.create_access_token(
            {
                "sub": self.customer.email,
                "customer_id": self.customer.id,
                "token_version": self.customer.token_version,
                "type": "customer",
            }
        )
        self.h = {"Cookie": f"customer_access_token={token}"}

    def test_orders_list_includes_fiscal_flags(self):
        r = self.client.get("/customer/orders", headers=self.h)
        self.assertEqual(r.status_code, 200, r.text)
        by_id = {o["id"]: o for o in r.json()["orders"]}
        self.assertFalse(by_id[self.order_off.id]["fiscal_invoicing_available"])
        self.assertTrue(by_id[self.order_on.id]["fiscal_invoicing_available"])
        self.assertTrue(by_id[self.order_on.id]["invoice_eligible"])
        self.assertFalse(by_id[self.order_pending.id]["invoice_eligible"])

    def test_issue_fails_when_fiscal_off(self):
        r = self.client.post(
            f"/customer/orders/{self.order_off.id}/fiscal-invoice/issue",
            headers=self.h,
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()["detail"]["code"], "customer_fiscal_disabled")

    def test_issue_fails_when_not_paid(self):
        r = self.client.post(
            f"/customer/orders/{self.order_pending.id}/fiscal-invoice/issue",
            headers=self.h,
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()["detail"]["code"], "customer_invoice_not_ready")

    def test_issue_and_html_when_fiscal_on(self):
        with patch("app.fiscal_invoice_service.submit_sandbox"):
            r = self.client.post(
                f"/customer/orders/{self.order_on.id}/fiscal-invoice/issue",
                headers=self.h,
            )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["order_id"], self.order_on.id)
        self.assertTrue(body["full_number"])

        r2 = self.client.get(
            f"/customer/orders/{self.order_on.id}/fiscal-invoice",
            headers=self.h,
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["full_number"], body["full_number"])

        with patch("app.fiscal_invoice_service.submit_sandbox"):
            html = self.client.get(
                f"/customer/orders/{self.order_on.id}/invoice",
                headers=self.h,
            )
        self.assertEqual(html.status_code, 200, html.text[:500])
        self.assertIn("text/html", html.headers.get("content-type", ""))
        self.assertIn(body["full_number"], html.text)

        self.session.refresh(self.order_on)
        self.assertIsNotNone(self.order_on.billing_customer_id)
        bc = self.session.get(models.BillingCustomer, self.order_on.billing_customer_id)
        self.assertIsNotNone(bc)
        assert bc is not None
        self.assertEqual(bc.email, self.customer.email)
        self.assertEqual(bc.tax_id, self.customer.tax_id)

    def test_cannot_access_other_customers_order(self):
        other = models.Customer(
            email="other-portal@amvara.de",
            hashed_password=security.get_password_hash("secretpass1"),
            email_verified=True,
        )
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)
        foreign = models.Order(
            tenant_id=self.tenant_on.id,
            status=models.OrderStatus.paid,
            customer_id=other.id,
            paid_at=datetime.now(timezone.utc),
        )
        self.session.add(foreign)
        self.session.commit()
        self.session.refresh(foreign)

        r = self.client.post(
            f"/customer/orders/{foreign.id}/fiscal-invoice/issue",
            headers=self.h,
        )
        self.assertEqual(r.status_code, 404, r.text)

    def test_unverified_email_blocked(self):
        self.customer.email_verified = False
        self.session.add(self.customer)
        self.session.commit()
        r = self.client.post(
            f"/customer/orders/{self.order_on.id}/fiscal-invoice/issue",
            headers=self.h,
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(r.json()["detail"]["code"], "customer_invoice_email_unverified")


if __name__ == "__main__":
    unittest.main()
