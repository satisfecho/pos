"""Order change audit log (#473): events on mark/unmark/delete + owner/admin read API."""

from __future__ import annotations

from datetime import date, timedelta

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


class TestOrderChangeAudit(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Audit Cafe 473",
            unmark_paid_managers_only=True,
            delete_paid_orders_owner_only=False,
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.owner = models.User(
            email="audit-owner-473@amvara.de",
            hashed_password=pwd,
            full_name="Owner Audit",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.admin = models.User(
            email="audit-admin-473@amvara.de",
            hashed_password=pwd,
            full_name="Admin Audit",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="audit-waiter-473@amvara.de",
            hashed_password=pwd,
            full_name="Waiter Audit",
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
            name="T-A",
            token="audit-473-t1",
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
            name="Soup",
            price_cents=400,
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def _make_order(self) -> models.Order:
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.pending,
            session_id=f"audit-473-{self.tenant.id}",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=self.product.id,
            product_name=self.product.name,
            quantity=1,
            price_cents=400,
            status=models.OrderItemStatus.pending,
        )
        self.session.add(item)
        self.session.commit()
        return order

    def test_unmark_and_soft_delete_write_events(self) -> None:
        order = self._make_order()
        r = self.client.put(
            f"/orders/{order.id}/mark-paid",
            json={"payment_method": "cash"},
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)

        r = self.client.put(
            f"/orders/{order.id}/unmark-paid",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)

        r = self.client.delete(
            f"/orders/{order.id}",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)

        rows = list(
            self.session.exec(
                select(models.OrderChangeEvent).where(
                    models.OrderChangeEvent.order_id == order.id
                )
            ).all()
        )
        actions = {e.action for e in rows}
        self.assertIn(order_audit_svc.ACTION_MARK_PAID, actions)
        self.assertIn(order_audit_svc.ACTION_UNMARK_PAID, actions)
        self.assertIn(order_audit_svc.ACTION_SOFT_DELETE, actions)
        soft = next(e for e in rows if e.action == order_audit_svc.ACTION_SOFT_DELETE)
        self.assertEqual(soft.actor_user_id, self.owner.id)

    def test_owner_can_list_events_waiter_forbidden(self) -> None:
        order = self._make_order()
        self.client.put(
            f"/orders/{order.id}/mark-paid",
            json={"payment_method": "cash"},
            headers=_bearer_headers(self.owner),
        )
        r = self.client.get(
            f"/orders/{order.id}/change-events",
            headers=_bearer_headers(self.owner),
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertGreaterEqual(body["count"], 1)
        self.assertEqual(body["events"][0]["action"], order_audit_svc.ACTION_MARK_PAID)

        r = self.client.get(
            f"/orders/{order.id}/change-events",
            headers=_bearer_headers(self.waiter),
        )
        self.assertEqual(r.status_code, 403, r.text)

        today = date.today().isoformat()
        r = self.client.get(
            f"/orders/change-events?from_date={today}&to_date={today}",
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertGreaterEqual(r.json()["count"], 1)

    def test_item_cancel_writes_event(self) -> None:
        order = self._make_order()
        item = self.session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == order.id)
        ).first()
        assert item is not None
        r = self.client.put(
            f"/orders/{order.id}/items/{item.id}/cancel",
            json={"reason": "Guest left"},
            headers=_bearer_headers(self.admin),
        )
        self.assertEqual(r.status_code, 200, r.text)
        rows = list(
            self.session.exec(
                select(models.OrderChangeEvent).where(
                    models.OrderChangeEvent.order_id == order.id,
                    models.OrderChangeEvent.action == order_audit_svc.ACTION_ITEM_CANCEL,
                )
            ).all()
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].actor_user_id, self.admin.id)
