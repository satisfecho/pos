"""Per-floor terrace/floor surcharge (#482)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.order_payment_service import order_due_cents, order_floor_surcharge_cents


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestFloorSurcharge(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Terrace Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="floor-surcharge-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

        self.floor = models.Floor(
            tenant_id=self.tenant.id,
            name="Terrasse",
            sort_order=1,
            seating_zone="outdoor",
            surcharge_percent=10,
        )
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(self.floor)

        self.table = models.Table(
            tenant_id=self.tenant.id,
            name="T-T1",
            floor_id=self.floor.id,
            seat_count=4,
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.product = models.Product(
            tenant_id=self.tenant.id,
            name="Cafe",
            price_cents=1000,
            category="Drinks",
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def _make_table_order(self, *, price_cents: int = 1000) -> models.Order:
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.pending,
            order_channel=models.OrderChannel.table,
            customer_name="Guest",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=self.product.id,
            product_name=self.product.name,
            quantity=1,
            price_cents=price_cents,
            status=models.OrderItemStatus.pending,
        )
        self.session.add(item)
        self.session.commit()
        self.session.refresh(order)
        return order

    def test_default_floor_surcharge_is_zero(self) -> None:
        floor = models.Floor(
            tenant_id=self.tenant.id,
            name="Main",
            sort_order=0,
        )
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.assertEqual(int(floor.surcharge_percent or 0), 0)

    def test_order_due_includes_live_floor_surcharge(self) -> None:
        order = self._make_table_order(price_cents=1000)
        self.assertEqual(order_floor_surcharge_cents(self.session, order), 100)
        self.assertEqual(order_due_cents(self.session, order, include_tip=True), 1100)

    def test_delivery_order_has_no_floor_surcharge(self) -> None:
        order = models.Order(
            tenant_id=self.tenant.id,
            status=models.OrderStatus.pending,
            order_channel=models.OrderChannel.satisfecho_delivery,
            delivery_fee_cents=250,
            customer_name="Delivery",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=self.product.id,
            product_name="Cafe",
            quantity=1,
            price_cents=1000,
            status=models.OrderItemStatus.pending,
        )
        self.session.add(item)
        self.session.commit()
        self.assertEqual(order_floor_surcharge_cents(self.session, order), 0)
        self.assertEqual(order_due_cents(self.session, order, include_tip=True), 1250)

    def test_put_floor_surcharge_percent_and_orders_list(self) -> None:
        ah = _bearer_headers(self.admin)
        bad = self.client.put(
            f"/floors/{self.floor.id}",
            headers=ah,
            json={"surcharge_percent": 150},
        )
        self.assertEqual(bad.status_code, 400, bad.text)

        ok = self.client.put(
            f"/floors/{self.floor.id}",
            headers=ah,
            json={"surcharge_percent": 15},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json().get("surcharge_percent"), 15)

        order = self._make_table_order(price_cents=1000)
        listed = self.client.get("/orders", headers=ah)
        self.assertEqual(listed.status_code, 200, listed.text)
        match = next((o for o in listed.json() if o["id"] == order.id), None)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match["floor_surcharge_cents"], 150)
        self.assertEqual(match["floor_surcharge_percent"], 15)
        self.assertEqual(match["total_cents"], 1150)
        self.assertEqual(match["amount_due_cents"], 1150)

    def test_mark_paid_snapshots_surcharge(self) -> None:
        order = self._make_table_order(price_cents=1000)
        ah = _bearer_headers(self.admin)
        r = self.client.put(
            f"/orders/{order.id}/mark-paid",
            headers=ah,
            json={"payment_method": "cash"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(order)
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(order.floor_surcharge_cents, 100)
        self.assertEqual(order.floor_surcharge_percent, 10)

        # Changing floor % must not change paid order due
        self.floor.surcharge_percent = 50
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(order)
        self.assertEqual(order_due_cents(self.session, order, include_tip=True), 1100)

        un = self.client.put(f"/orders/{order.id}/unmark-paid", headers=ah)
        self.assertEqual(un.status_code, 200, un.text)
        self.session.refresh(order)
        self.assertEqual(order.floor_surcharge_cents, 0)
        self.assertEqual(order.floor_surcharge_percent, 0)
        # Live again at 50%
        self.assertEqual(order_due_cents(self.session, order, include_tip=True), 1500)
