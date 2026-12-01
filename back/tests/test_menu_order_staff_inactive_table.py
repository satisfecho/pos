"""Staff can add items with staff_access even when the table session is inactive."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlmodel import select

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.main import _sign_staff_menu_token


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestMenuOrderStaffInactiveTable(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        tenant = models.Tenant(name=f"Staff Add {suffix}")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id

        owner = models.User(
            email=f"staff-add-{suffix}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(owner)
        self.session.commit()
        self.session.refresh(owner)
        self.owner = owner
        self.headers = _bearer_headers(owner)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=tenant.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)

        table = models.Table(
            name="T-inactive",
            token=f"tok-inactive-{suffix}",
            floor_id=floor.id,
            tenant_id=tenant.id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rectangle",
            width=80,
            height=80,
            seat_count=4,
            is_active=False,
            active_order_id=None,
            order_pin=None,
        )
        self.session.add(table)
        self.session.commit()
        self.session.refresh(table)
        self.table = table

        product = models.Product(
            name=f"Cola-{suffix}",
            price_cents=250,
            tenant_id=tenant.id,
            category="Beverages",
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)
        self.product = product

        order = models.Order(
            table_id=table.id,
            tenant_id=tenant.id,
            status=models.OrderStatus.completed,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.order = order

    def test_guest_blocked_when_inactive(self) -> None:
        r = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 1}],
                "session_id": "guest-session-1",
            },
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.assertIn("activate", r.json()["detail"].lower())

    def test_staff_can_add_to_target_order_when_inactive(self) -> None:
        staff_token = _sign_staff_menu_token(self.table.token)
        r = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 1,
                        "source": "product",
                    }
                ],
                "staff_access": staff_token,
                "target_order_id": self.order.id,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.table)
        self.session.refresh(self.order)
        self.assertTrue(self.table.is_active)
        self.assertEqual(self.table.active_order_id, self.order.id)
        rows = self.session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
        ).all()
        self.assertGreaterEqual(len(rows), 1)

    def test_staff_menu_token_endpoint(self) -> None:
        r = self.client.get(
            f"/tables/{self.table.id}/staff-menu-token",
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue((r.json().get("token") or "").strip())

    def test_guest_get_menu_blocked_when_inactive(self) -> None:
        r = self.client.get(f"/menu/{self.table.token}")
        self.assertEqual(r.status_code, 403, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "TABLE_CLOSED")

    def test_staff_get_menu_allowed_when_inactive(self) -> None:
        staff_token = _sign_staff_menu_token(self.table.token, self.owner.id)
        r = self.client.get(
            f"/menu/{self.table.token}",
            params={"staff_access": staff_token},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertFalse(body.get("table_is_active"))
        self.assertFalse(body.get("table_requires_pin"))
        self.assertGreaterEqual(len(body.get("products") or []), 1)
        self.assertEqual(body.get("staff_display_name"), "Owner")

    def test_staff_menu_token_includes_display_name(self) -> None:
        r = self.client.get(
            f"/tables/{self.table.id}/staff-menu-token",
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("staff_display_name"), "Owner")
        self.assertEqual(body.get("staff_user_id"), self.owner.id)
        token = body.get("token") or ""
        r2 = self.client.get(
            f"/menu/{self.table.token}",
            params={"staff_access": token},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json().get("staff_display_name"), "Owner")
