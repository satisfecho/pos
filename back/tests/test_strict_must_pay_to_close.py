"""Strict must-pay-to-close tenant setting (#465)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestStrictMustPayToClose(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Strict Pay Cafe",
            strict_must_pay_to_close=True,
            strict_must_pay_dine_in=True,
            strict_must_pay_takeaway=True,
            strict_must_pay_delivery=False,
            strict_must_pay_allow_override=True,
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret-pass")
        self.owner = models.User(
            email="strict-owner-465@amvara.de",
            hashed_password=pwd,
            full_name="Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.admin = models.User(
            email="strict-admin-465@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="strict-waiter-465@amvara.de",
            hashed_password=pwd,
            full_name="Waiter",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.owner)
        self.session.add(self.admin)
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.admin)
        self.session.refresh(self.waiter)

        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T-S",
            token="strict-465-t1",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=2,
            is_active=True,
            order_pin="1234",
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

    def _unpaid_order(self, *, channel: models.OrderChannel | None = None) -> models.Order:
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.pending,
            session_id="strict-465-sess",
            order_channel=channel or models.OrderChannel.table,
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
                status=models.OrderItemStatus.pending,
            )
        )
        self.table.active_order_id = order.id
        self.session.add(self.table)
        self.session.commit()
        return order

    def test_default_off_allows_close(self) -> None:
        self.tenant.strict_must_pay_to_close = False
        self.session.add(self.tenant)
        self.session.commit()
        order = self._unpaid_order()
        r = self.client.post(
            f"/tables/{self.table.id}/close",
            headers=_bearer_headers(self.waiter),
            json={},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(order)
        self.assertIsNone(self.table.active_order_id)

    def test_blocks_close_when_unpaid(self) -> None:
        self._unpaid_order()
        r = self.client.post(
            f"/tables/{self.table.id}/close",
            headers=_bearer_headers(self.waiter),
            json={},
        )
        self.assertEqual(r.status_code, 409, r.text)
        detail = r.json().get("detail")
        self.assertIsInstance(detail, dict)
        self.assertEqual(detail.get("code"), "strict_must_pay_required")

    def test_owner_override_closes(self) -> None:
        from sqlmodel import select

        order = self._unpaid_order()
        r = self.client.post(
            f"/tables/{self.table.id}/close",
            headers=_bearer_headers(self.owner),
            json={"override_password": "secret-pass"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        events = self.session.exec(
            select(models.OrderChangeEvent).where(
                models.OrderChangeEvent.order_id == order.id,
                models.OrderChangeEvent.action == "strict_must_pay_override",
            )
        ).all()
        self.assertEqual(len(events), 1)

    def test_blocks_soft_delete_unpaid(self) -> None:
        order = self._unpaid_order()
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 409, r.text)

    def test_blocks_status_completed_unpaid(self) -> None:
        order = self._unpaid_order()
        r = self.client.put(
            f"/orders/{order.id}/status",
            headers=_bearer_headers(self.waiter),
            json={"status": "completed"},
        )
        self.assertEqual(r.status_code, 409, r.text)

    def test_delivery_not_blocked_by_default(self) -> None:
        order = self._unpaid_order(channel=models.OrderChannel.satisfecho_delivery)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(order)
        self.assertIsNotNone(order.deleted_at)

    def test_delivery_blocked_when_enabled(self) -> None:
        self.tenant.strict_must_pay_delivery = True
        self.session.add(self.tenant)
        self.session.commit()
        order = self._unpaid_order(channel=models.OrderChannel.satisfecho_delivery)
        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 409, r.text)

    def test_settings_roundtrip_and_policy(self) -> None:
        r = self.client.put(
            "/tenant/settings",
            headers=_bearer_headers(self.owner),
            json={
                "strict_must_pay_to_close": True,
                "strict_must_pay_dine_in": True,
                "strict_must_pay_takeaway": False,
                "strict_must_pay_delivery": True,
                "strict_must_pay_allow_override": False,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["strict_must_pay_to_close"])
        self.assertFalse(body["strict_must_pay_takeaway"])
        self.assertTrue(body["strict_must_pay_delivery"])
        self.assertFalse(body["strict_must_pay_allow_override"])

        policy = self.client.get(
            "/tenant/order-payment-policy",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(policy.status_code, 200, policy.text)
        p = policy.json()
        self.assertTrue(p["strict_must_pay_to_close"])
        self.assertFalse(p["can_strict_must_pay_override"])

    def test_wrong_override_password(self) -> None:
        self._unpaid_order()
        r = self.client.post(
            f"/tables/{self.table.id}/close",
            headers=_bearer_headers(self.owner),
            json={"override_password": "wrong"},
        )
        self.assertEqual(r.status_code, 403, r.text)
