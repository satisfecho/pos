"""Soft-delete paid/completed orders: owner-only by default (#472)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.permissions import can_soft_delete_order, order_affects_sales_reports


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestDeletePaidOrdersOwnerOnly(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Delete Policy Cafe",
            delete_paid_orders_owner_only=True,
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.owner = models.User(
            email="delete-owner-472@amvara.de",
            hashed_password=pwd,
            full_name="Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.admin = models.User(
            email="delete-admin-472@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.owner)
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.admin)

        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T-D",
            token="delete-472-t1",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=2,
            is_active=True,
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.product = models.Product(
            tenant_id=self.tenant.id,
            name="Tea",
            price_cents=250,
            category="Drinks",
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def _order(self, *, status: models.OrderStatus, paid: bool = False) -> models.Order:
        now = datetime.now(timezone.utc)
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=status,
            session_id=f"delete-472-{status.value}",
            paid_at=now if paid else None,
            payment_method="cash" if paid else None,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.session.add(
            models.OrderItem(
                order_id=order.id,
                product_id=self.product.id,
                product_name=self.product.name,
                quantity=1,
                price_cents=250,
                status=models.OrderItemStatus.delivered,
            )
        )
        self.session.commit()
        return order

    def test_helpers(self) -> None:
        paid = self._order(status=models.OrderStatus.paid, paid=True)
        pending = self._order(status=models.OrderStatus.pending, paid=False)
        self.assertTrue(order_affects_sales_reports(paid))
        self.assertFalse(order_affects_sales_reports(pending))
        self.assertTrue(can_soft_delete_order(self.owner, paid, delete_paid_owner_only=True))
        self.assertFalse(can_soft_delete_order(self.admin, paid, delete_paid_owner_only=True))
        self.assertTrue(can_soft_delete_order(self.admin, pending, delete_paid_owner_only=True))
        self.assertTrue(can_soft_delete_order(self.admin, paid, delete_paid_owner_only=False))

    def test_admin_forbidden_paid_when_owner_only(self) -> None:
        order = self._order(status=models.OrderStatus.paid, paid=True)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 403, r.text)

    def test_admin_can_delete_unpaid(self) -> None:
        order = self._order(status=models.OrderStatus.pending, paid=False)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(order)
        self.assertIsNotNone(order.deleted_at)
        self.assertEqual(order.deleted_by_user_id, self.admin.id)

    def test_owner_can_delete_paid(self) -> None:
        order = self._order(status=models.OrderStatus.paid, paid=True)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(order)
        self.assertEqual(order.deleted_by_user_id, self.owner.id)

    def test_admin_allowed_paid_when_setting_off(self) -> None:
        self.tenant.delete_paid_orders_owner_only = False
        self.session.add(self.tenant)
        self.session.commit()
        order = self._order(status=models.OrderStatus.completed, paid=True)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)

        policy = self.client.get(
            "/tenant/order-payment-policy",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(policy.status_code, 200)
        body = policy.json()
        self.assertFalse(body["delete_paid_orders_owner_only"])
        self.assertTrue(body["can_delete_paid_orders"])
