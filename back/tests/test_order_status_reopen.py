"""Reopen a completed order by moving status back to ready (remaps delivered lines)."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlmodel import select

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


class TestOrderStatusReopen(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        tenant = models.Tenant(name=f"Reopen {suffix}")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)

        owner = models.User(
            email=f"reopen-{suffix}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(owner)
        self.session.commit()
        self.session.refresh(owner)
        self.headers = _bearer_headers(owner)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=tenant.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)

        table = models.Table(
            name="T15",
            token=f"tok-reopen-{suffix}",
            floor_id=floor.id,
            tenant_id=tenant.id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rectangle",
            width=80,
            height=80,
            seat_count=4,
            is_active=True,
        )
        self.session.add(table)
        self.session.commit()
        self.session.refresh(table)

        product = models.Product(
            name=f"Pizza-{suffix}",
            price_cents=1000,
            tenant_id=tenant.id,
            category="Food",
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)

        order = models.Order(
            table_id=table.id,
            tenant_id=tenant.id,
            status=models.OrderStatus.completed,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.order = order

        item = models.OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            price_cents=1000,
            quantity=1,
            status=models.OrderItemStatus.delivered,
        )
        self.session.add(item)
        self.session.commit()
        self.session.refresh(item)
        self.item = item

    def test_completed_to_ready_remaps_delivered_items(self) -> None:
        r = self.client.put(
            f"/orders/{self.order.id}/status",
            headers=self.headers,
            json={"status": "ready"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.order)
        self.session.refresh(self.item)
        self.assertEqual(self.order.status, models.OrderStatus.ready)
        self.assertEqual(self.item.status, models.OrderItemStatus.ready)

        listed = self.client.get("/orders", headers=self.headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        row = next(o for o in listed.json() if o["id"] == self.order.id)
        self.assertEqual(row["status"], "ready")
