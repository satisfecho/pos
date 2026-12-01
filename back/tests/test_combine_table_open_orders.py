"""POST /tables/{id}/combine-open-orders: merge unpaid session orders for payment."""

from __future__ import annotations

import uuid
from datetime import timedelta

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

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


class TestCombineTableOpenOrders(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        tenant = models.Tenant(name=f"Combine {suffix}")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id

        owner = models.User(
            email=f"combine-{suffix}@amvara.de",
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

        self.table = models.Table(
            name="T17",
            token=f"tok-t17-{suffix}",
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
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.product = models.Product(
            name=f"Cola-{suffix}",
            price_cents=240,
            tenant_id=tenant.id,
            category="Drinks",
            is_available=True,
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

    def _make_order(self, *, name: str) -> models.Order:
        o = models.Order(
            table_id=self.table.id,
            tenant_id=self.tenant_id,
            status=models.OrderStatus.ready,
            customer_name=name,
            session_id=f"sess-{uuid.uuid4().hex[:8]}",
            order_channel=models.OrderChannel.table,
        )
        self.session.add(o)
        self.session.commit()
        self.session.refresh(o)
        self.session.add(
            models.OrderItem(
                order_id=o.id,
                product_id=self.product.id,
                product_name=self.product.name,
                price_cents=240,
                quantity=1,
                status=models.OrderItemStatus.delivered,
            )
        )
        self.session.commit()
        return o

    def test_combine_two_unpaid_orders(self) -> None:
        a = self._make_order(name="Alice")
        b = self._make_order(name="Bob")
        self.table.active_order_id = a.id
        self.session.add(self.table)
        self.session.commit()

        r = self.client.post(
            f"/tables/{self.table.id}/combine-open-orders",
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["order_id"], a.id)
        self.assertEqual(body["merged_from_order_ids"], [b.id])

        self.session.refresh(a)
        self.session.refresh(b)
        self.session.refresh(self.table)
        self.assertIsNotNone(b.deleted_at)
        self.assertIsNone(a.deleted_at)
        self.assertEqual(self.table.active_order_id, a.id)
        self.assertIn("Alice", a.customer_name or "")
        self.assertIn("Bob", a.customer_name or "")

        rows = self.session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == a.id)
        ).all()
        self.assertEqual(len(rows), 2)

    def test_combine_returns_response_under_slowapi_headers(self) -> None:
        """PgClientTestCase disables rate limits; re-enable so SlowAPI injects headers.

        A plain dict return raises: parameter `response` must be an instance of
        starlette.responses.Response (ASGI 500 after a successful merge). #486
        """
        from app.rate_limits import limiter

        a = self._make_order(name="Alice")
        b = self._make_order(name="Bob")
        self.table.active_order_id = a.id
        self.session.add(self.table)
        self.session.commit()

        if not hasattr(limiter, "enabled"):
            self.skipTest("SlowAPI limiter unavailable")

        previous = limiter.enabled
        limiter.enabled = True
        try:
            r = self.client.post(
                f"/tables/{self.table.id}/combine-open-orders",
                headers=self.headers,
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.assertNotEqual(r.status_code, 500)
            hdrs = {k.lower(): v for k, v in r.headers.items()}
            self.assertIn("x-ratelimit-limit", hdrs)
            body = r.json()
            self.assertEqual(body["order_id"], a.id)
            self.assertEqual(body["merged_from_order_ids"], [b.id])
        finally:
            limiter.enabled = previous

    def test_reject_single_order(self) -> None:
        self._make_order(name="Solo")
        r = self.client.post(
            f"/tables/{self.table.id}/combine-open-orders",
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 400, r.text)

    def test_combine_prefers_newest_live_over_old_completed(self) -> None:
        """When active_order_id is paid/missing from open set, do not absorb into oldest completed."""
        old = self._make_order(name="OldCompleted")
        old.status = models.OrderStatus.completed
        self.session.add(old)
        self.session.commit()

        live_a = self._make_order(name="LiveA")
        live_b = self._make_order(name="LiveB")
        self.table.active_order_id = None
        self.session.add(self.table)
        self.session.commit()

        r = self.client.post(
            f"/tables/{self.table.id}/combine-open-orders",
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["order_id"], live_b.id)
        self.assertCountEqual(body["merged_from_order_ids"], [old.id, live_a.id])

        self.session.refresh(old)
        self.session.refresh(live_a)
        self.session.refresh(live_b)
        self.assertIsNotNone(old.deleted_at)
        self.assertIsNotNone(live_a.deleted_at)
        self.assertIsNone(live_b.deleted_at)
        self.assertEqual(live_b.status, models.OrderStatus.ready)
        items = self.session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == live_b.id)
        ).all()
        self.assertEqual(len(items), 3)
