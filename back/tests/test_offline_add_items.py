"""Offline add-item to open order: fingerprint conflict + force (#590)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from sqlmodel import select

from app import models, security
from app.offline_order_service import compute_order_fingerprint


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestOfflineAddItemsApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Offline Add Tenant")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.owner = models.User(
            email="owner-offline-add@test.local",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner",
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        self.session.commit()
        self.session.refresh(self.owner)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=self.tenant.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)

        self.table = models.Table(
            name="T01",
            token="tok-offline-add-t01",
            floor_id=floor.id,
            tenant_id=self.tenant.id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=4,
            is_active=True,
        )
        self.session.add(self.table)

        self.product = models.Product(
            name="Coffee",
            price_cents=250,
            tenant_id=self.tenant.id,
        )
        self.product2 = models.Product(
            name="Tea",
            price_cents=200,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.product)
        self.session.add(self.product2)
        self.session.commit()
        self.session.refresh(self.table)
        self.session.refresh(self.product)
        self.session.refresh(self.product2)

        now = datetime.now(timezone.utc)
        self.order = models.Order(
            table_id=self.table.id,
            tenant_id=self.tenant.id,
            status=models.OrderStatus.pending,
            created_at=now,
        )
        self.session.add(self.order)
        self.session.flush()
        oi = models.OrderItem(
            order_id=self.order.id,
            product_id=self.product.id,
            product_name=self.product.name,
            quantity=1,
            price_cents=self.product.price_cents,
            status=models.OrderItemStatus.pending,
        )
        self.session.add(oi)
        self.table.active_order_id = self.order.id
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.order)
        self.session.refresh(oi)
        self.seed_item = oi

        other = models.Tenant(name="Other Offline Add")
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)
        self.other_owner = models.User(
            email="owner-other-offline-add@test.local",
            hashed_password=security.get_password_hash("x"),
            full_name="Other",
            tenant_id=other.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.other_owner)
        self.session.commit()
        self.session.refresh(self.other_owner)

    def _fp(self) -> str:
        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
            ).all()
        )
        order = self.session.get(models.Order, self.order.id)
        assert order is not None
        return compute_order_fingerprint(order, items)

    def _payload(self, key: str = "offline-add-key-001234", *, force: bool = False, fp: str | None = None) -> dict:
        return {
            "idempotency_key": key,
            "order_id": self.order.id,
            "table_id": self.table.id,
            "items": [{"product_id": self.product2.id, "quantity": 1}],
            "expected_fingerprint": fp if fp is not None else self._fp(),
            "force": force,
        }

    def test_add_item_happy_and_idempotent(self) -> None:
        headers = _bearer_headers(self.owner)
        fp = self._fp()
        r1 = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(fp=fp),
            headers=headers,
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        body1 = r1.json()
        self.assertIn(body1["status"], ("created", "forced"))
        self.assertEqual(body1["order_id"], self.order.id)

        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
            ).all()
        )
        self.assertEqual(len(items), 2)

        r2 = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(fp=fp),
            headers=headers,
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["status"], "duplicate")
        self.assertEqual(r2.json()["order_id"], self.order.id)
        items2 = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
            ).all()
        )
        self.assertEqual(len(items2), 2)

    def test_fingerprint_mismatch_conflict(self) -> None:
        headers = _bearer_headers(self.owner)
        stale_fp = self._fp()
        # Mutate server order after client captured fingerprint
        self.seed_item.quantity = 3
        self.session.add(self.seed_item)
        self.session.commit()

        r = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(key="offline-add-conflict-01", fp=stale_fp),
            headers=headers,
        )
        self.assertEqual(r.status_code, 409, r.text)
        detail = r.json()["detail"]
        self.assertEqual(detail["code"], "order_changed")
        self.assertEqual(detail["order_id"], self.order.id)
        self.assertTrue(detail.get("current_fingerprint"))

        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
            ).all()
        )
        self.assertEqual(len(items), 1)

    def test_force_applies_after_conflict(self) -> None:
        headers = _bearer_headers(self.owner)
        stale_fp = self._fp()
        self.seed_item.quantity = 2
        self.session.add(self.seed_item)
        self.session.commit()

        key = "offline-add-force-0001"
        r1 = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(key=key, fp=stale_fp),
            headers=headers,
        )
        self.assertEqual(r1.status_code, 409, r1.text)

        r2 = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(key=key, fp=stale_fp, force=True),
            headers=headers,
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["status"], "forced")
        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order.id)
            ).all()
        )
        self.assertEqual(len(items), 2)

    def test_paid_order_conflict(self) -> None:
        headers = _bearer_headers(self.owner)
        self.order.paid_at = datetime.now(timezone.utc)
        self.order.status = models.OrderStatus.paid
        self.order.payment_method = "cash"
        self.session.add(self.order)
        self.session.commit()
        fp = self._fp()

        r = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(key="offline-add-paid-0001", fp=fp),
            headers=headers,
        )
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(r.json()["detail"]["code"], "order_not_open")

    def test_tenant_isolation(self) -> None:
        headers = _bearer_headers(self.other_owner)
        r = self.client.post(
            "/orders/offline-add-items",
            json=self._payload(key="offline-add-tenant-01"),
            headers=headers,
        )
        self.assertEqual(r.status_code, 404, r.text)


if __name__ == "__main__":
    unittest.main()
