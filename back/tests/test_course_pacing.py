"""KDS course pacing hold/fire (#511)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.course_pacing import (
    initial_item_held,
    line_pacing_fields,
    normalize_course,
    tenant_course_pacing_enabled,
)
from app.kitchen_stations_util import product_skips_kitchen


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestCoursePacingHelpers(PgClientTestCase):
    def test_normalize_and_initial_held(self) -> None:
        self.assertEqual(normalize_course(None), 1)
        self.assertEqual(normalize_course(0), 1)
        self.assertEqual(normalize_course(99), 9)
        self.assertEqual(normalize_course(3), 3)

        tenant_off = models.Tenant(name="Off", timezone="UTC", course_pacing_enabled=False)
        tenant_on = models.Tenant(name="On", timezone="UTC", course_pacing_enabled=True)
        p1 = models.Product(name="Soup", price_cents=100, tenant_id=1, course=1)
        p2 = models.Product(name="Steak", price_cents=200, tenant_id=1, course=2)
        p_skip = models.Product(
            name="Bottle", price_cents=300, tenant_id=1, course=2, skip_kitchen=True
        )

        self.assertFalse(tenant_course_pacing_enabled(tenant_off))
        self.assertTrue(tenant_course_pacing_enabled(tenant_on))
        self.assertFalse(initial_item_held(tenant=tenant_on, product=p1, skip_kitchen=False))
        self.assertTrue(initial_item_held(tenant=tenant_on, product=p2, skip_kitchen=False))
        self.assertFalse(
            initial_item_held(
                tenant=tenant_on, product=p_skip, skip_kitchen=product_skips_kitchen(p_skip)
            )
        )
        self.assertFalse(initial_item_held(tenant=tenant_off, product=p2, skip_kitchen=False))
        course, held = line_pacing_fields(tenant=tenant_on, product=p2, skip_kitchen=False)
        self.assertEqual(course, 2)
        self.assertTrue(held)


class TestCoursePacingApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Pacing Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="course-pacing-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.floor = models.Floor(tenant_id=self.tenant.id, name="Main")
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(self.admin)
        self.session.refresh(self.floor)

        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            name="T99",
            token="pace-tok-511",
            seat_count=4,
            is_active=True,
        )
        self.starter = models.Product(
            tenant_id=self.tenant.id,
            name="Soup course1",
            price_cents=500,
            category="Starters",
            course=1,
        )
        self.main = models.Product(
            tenant_id=self.tenant.id,
            name="Steak course2",
            price_cents=1800,
            category="Main Course",
            course=2,
        )
        self.session.add(self.table)
        self.session.add(self.starter)
        self.session.add(self.main)
        self.session.commit()
        self.session.refresh(self.table)
        self.session.refresh(self.starter)
        self.session.refresh(self.main)

    def test_settings_and_hold_fire(self) -> None:
        ah = _bearer_headers(self.admin)

        r = self.client.get("/tenant/kitchen-display-settings", headers=ah)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json().get("course_pacing_enabled"))

        put = self.client.put(
            "/tenant/kitchen-display-settings",
            headers=ah,
            json={"course_pacing_enabled": True},
        )
        self.assertEqual(put.status_code, 200, put.text)
        self.assertTrue(put.json().get("course_pacing_enabled"))

        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.pending,
            session_id="pace-sess",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)

        i1 = models.OrderItem(
            order_id=order.id,
            product_id=self.starter.id,
            product_name=self.starter.name,
            quantity=1,
            price_cents=self.starter.price_cents,
            status=models.OrderItemStatus.pending,
            course=1,
            held=False,
        )
        i2 = models.OrderItem(
            order_id=order.id,
            product_id=self.main.id,
            product_name=self.main.name,
            quantity=1,
            price_cents=self.main.price_cents,
            status=models.OrderItemStatus.pending,
            course=2,
            held=True,
        )
        self.session.add(i1)
        self.session.add(i2)
        self.session.commit()
        self.session.refresh(i1)
        self.session.refresh(i2)

        blocked = self.client.put(
            f"/orders/{order.id}/items/{i2.id}/status",
            headers=ah,
            json={"status": "preparing"},
        )
        self.assertEqual(blocked.status_code, 400, blocked.text)

        fire = self.client.put(f"/orders/{order.id}/items/{i2.id}/fire", headers=ah)
        self.assertEqual(fire.status_code, 200, fire.text)
        self.assertFalse(fire.json().get("held"))

        self.session.refresh(i2)
        self.assertFalse(i2.held)

        hold = self.client.put(f"/orders/{order.id}/items/{i1.id}/hold", headers=ah)
        self.assertEqual(hold.status_code, 200, hold.text)
        self.assertTrue(hold.json().get("held"))

        self.session.refresh(i1)
        self.assertTrue(i1.held)

        orders = self.client.get("/orders", headers=ah)
        self.assertEqual(orders.status_code, 200, orders.text)
        rows = orders.json()
        match = next(o for o in rows if o["id"] == order.id)
        by_id = {it["id"]: it for it in match["items"]}
        self.assertTrue(by_id[i1.id]["held"])
        self.assertFalse(by_id[i2.id]["held"])
        self.assertEqual(by_id[i2.id]["course"], 2)

    def test_hold_requires_pacing_enabled(self) -> None:
        ah = _bearer_headers(self.admin)
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.pending,
            session_id="pace-sess-2",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=self.starter.id,
            product_name=self.starter.name,
            quantity=1,
            price_cents=self.starter.price_cents,
            status=models.OrderItemStatus.pending,
            course=1,
            held=False,
        )
        self.session.add(item)
        self.session.commit()
        self.session.refresh(item)

        denied = self.client.put(f"/orders/{order.id}/items/{item.id}/hold", headers=ah)
        self.assertEqual(denied.status_code, 400, denied.text)
