"""Orders Phase 4 slice (#586): batch item status, mark-delivered, unpaid replace."""

from __future__ import annotations

from datetime import timedelta

from sqlmodel import select

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import order_audit as order_audit_svc


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestOrderItemBatchAndReplace(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Batch Cafe 586")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.waiter = models.User(
            email="batch-waiter-586@amvara.de",
            hashed_password=pwd,
            full_name="Waiter Batch",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.waiter)

        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T-586",
            token="batch-586-t1",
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

        self.product_a = models.Product(
            tenant_id=self.tenant.id, name="Soup", price_cents=400
        )
        self.product_b = models.Product(
            tenant_id=self.tenant.id, name="Salad", price_cents=650
        )
        self.session.add(self.product_a)
        self.session.add(self.product_b)
        self.session.commit()
        self.session.refresh(self.product_a)
        self.session.refresh(self.product_b)

    def _make_order_with_items(
        self, *, statuses: list[models.OrderItemStatus], paid: bool = False
    ) -> tuple[models.Order, list[models.OrderItem]]:
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.preparing,
            order_channel=models.OrderChannel.table,
        )
        if paid:
            from datetime import datetime, timezone

            order.status = models.OrderStatus.paid
            order.paid_at = datetime.now(timezone.utc)
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)

        items: list[models.OrderItem] = []
        for i, st in enumerate(statuses):
            prod = self.product_a if i % 2 == 0 else self.product_b
            item = models.OrderItem(
                order_id=order.id,
                product_id=prod.id,
                product_name=prod.name,
                quantity=1,
                price_cents=prod.price_cents,
                status=st,
            )
            self.session.add(item)
            items.append(item)
        self.session.commit()
        for it in items:
            self.session.refresh(it)
        return order, items

    def test_batch_status_updates_multiple_items(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[
                models.OrderItemStatus.pending,
                models.OrderItemStatus.pending,
                models.OrderItemStatus.preparing,
            ]
        )
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/batch-status",
            headers=headers,
            json={
                "items": [
                    {"item_id": items[0].id, "status": "preparing"},
                    {"item_id": items[1].id, "status": "ready"},
                ]
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["status"], "updated")
        self.assertEqual(len(body["updated"]), 2)

        self.session.refresh(items[0])
        self.session.refresh(items[1])
        self.session.refresh(items[2])
        self.assertEqual(items[0].status, models.OrderItemStatus.preparing)
        self.assertEqual(items[1].status, models.OrderItemStatus.ready)
        self.assertEqual(items[2].status, models.OrderItemStatus.preparing)

    def test_mark_delivered_batch(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[
                models.OrderItemStatus.ready,
                models.OrderItemStatus.ready,
                models.OrderItemStatus.preparing,
            ]
        )
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/mark-delivered",
            headers=headers,
            json={"item_ids": [items[0].id, items[1].id]},
        )
        self.assertEqual(res.status_code, 200, res.text)
        self.session.refresh(items[0])
        self.session.refresh(items[1])
        self.session.refresh(items[2])
        self.assertEqual(items[0].status, models.OrderItemStatus.delivered)
        self.assertEqual(items[1].status, models.OrderItemStatus.delivered)
        self.assertEqual(items[2].status, models.OrderItemStatus.preparing)

    def test_batch_rejects_held_item(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[models.OrderItemStatus.pending]
        )
        items[0].held = True
        self.session.add(items[0])
        self.session.commit()
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/batch-status",
            headers=headers,
            json={"items": [{"item_id": items[0].id, "status": "preparing"}]},
        )
        self.assertEqual(res.status_code, 400, res.text)

    def test_replace_unpaid_item(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[models.OrderItemStatus.pending]
        )
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/{items[0].id}/replace",
            headers=headers,
            json={"product_id": self.product_b.id, "source": "product"},
        )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["status"], "item_replaced")
        self.assertEqual(body["product_id"], self.product_b.id)
        self.assertEqual(body["product_name"], "Salad")
        self.assertEqual(body["price_cents"], 650)

        self.session.refresh(items[0])
        self.assertEqual(items[0].product_id, self.product_b.id)
        self.assertEqual(items[0].product_name, "Salad")
        self.assertEqual(items[0].price_cents, 650)

        events = self.session.exec(
            select(models.OrderChangeEvent).where(
                models.OrderChangeEvent.order_id == order.id,
                models.OrderChangeEvent.action == order_audit_svc.ACTION_ITEM_REPLACE,
            )
        ).all()
        self.assertEqual(len(events), 1)

    def test_replace_blocked_when_paid(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[models.OrderItemStatus.pending], paid=True
        )
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/{items[0].id}/replace",
            headers=headers,
            json={"product_id": self.product_b.id, "source": "product"},
        )
        self.assertEqual(res.status_code, 400, res.text)
        self.assertIn("paid", (res.json().get("detail") or "").lower())

    def test_replace_blocked_when_delivered(self) -> None:
        order, items = self._make_order_with_items(
            statuses=[models.OrderItemStatus.delivered]
        )
        headers = _bearer_headers(self.waiter)
        res = self.client.put(
            f"/orders/{order.id}/items/{items[0].id}/replace",
            headers=headers,
            json={"product_id": self.product_b.id, "source": "product"},
        )
        self.assertEqual(res.status_code, 400, res.text)
