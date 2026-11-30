"""Restrict unmark-paid to owner/admin by default (#471)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.permissions import can_unmark_order_paid


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestUnmarkPaidManagersOnly(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Cash Control Cafe",
            unmark_paid_managers_only=True,
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.admin = models.User(
            email="unmark-admin-471@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="unmark-waiter-471@amvara.de",
            hashed_password=pwd,
            full_name="Waiter",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.admin)
        self.session.refresh(self.waiter)

        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T-U",
            token="unmark-471-t1",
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
            name="Coffee",
            price_cents=300,
            category="Drinks",
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def _paid_order(self) -> models.Order:
        now = datetime.now(timezone.utc)
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.paid,
            session_id="unmark-471",
            paid_at=now,
            payment_method="cash",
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
                price_cents=300,
                status=models.OrderItemStatus.delivered,
            )
        )
        self.session.commit()
        return order

    def test_permission_helper(self) -> None:
        self.assertTrue(can_unmark_order_paid(self.admin, managers_only=True))
        self.assertFalse(can_unmark_order_paid(self.waiter, managers_only=True))
        self.assertTrue(can_unmark_order_paid(self.waiter, managers_only=False))

    def test_waiter_forbidden_when_restricted(self) -> None:
        order = self._paid_order()
        r = self.client.put(
            f"/orders/{order.id}/unmark-paid",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(r.status_code, 403, r.text)

        policy = self.client.get(
            "/tenant/order-payment-policy",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(policy.status_code, 200, policy.text)
        body = policy.json()
        self.assertTrue(body["unmark_paid_managers_only"])
        self.assertFalse(body["can_unmark_paid"])

    def test_admin_can_unmark_when_restricted(self) -> None:
        order = self._paid_order()
        r = self.client.put(
            f"/orders/{order.id}/unmark-paid",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["status"], "unmarked")

    def test_waiter_allowed_when_roles_include_waiter(self) -> None:
        self.tenant.unmark_paid_roles = ["owner", "admin", "waiter"]
        self.tenant.unmark_paid_managers_only = False
        self.session.add(self.tenant)
        self.session.commit()
        order = self._paid_order()
        r = self.client.put(
            f"/orders/{order.id}/unmark-paid",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(r.status_code, 200, r.text)

        policy = self.client.get(
            "/tenant/order-payment-policy",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(policy.status_code, 200)
        body = policy.json()
        self.assertFalse(body["unmark_paid_managers_only"])
        self.assertIn("waiter", body["unmark_paid_roles"])
        self.assertTrue(body["can_unmark_paid"])

    def test_settings_put_roles_syncs_legacy_flag(self) -> None:
        h = _bearer_headers(self.admin)
        r = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"unmark_paid_roles": ["owner", "admin", "waiter"]},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.tenant)
        self.assertFalse(self.tenant.unmark_paid_managers_only)
        self.assertIn("waiter", self.tenant.unmark_paid_roles or [])
