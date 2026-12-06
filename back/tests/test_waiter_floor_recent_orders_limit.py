"""Tenant waiter_floor_recent_orders_limit (#547)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.waiter_floor_settings import (
    WAITER_FLOOR_RECENT_ORDERS_DEFAULT,
    clamp_waiter_floor_recent_orders_limit,
    tenant_waiter_floor_recent_orders_limit,
)


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestWaiterFloorRecentOrdersHelpers(PgClientTestCase):
    def test_clamp(self) -> None:
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(None), WAITER_FLOOR_RECENT_ORDERS_DEFAULT)
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(5), 5)
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(0), 0)
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(20), 20)
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(-3), 0)
        self.assertEqual(clamp_waiter_floor_recent_orders_limit(99), 20)
        self.assertEqual(tenant_waiter_floor_recent_orders_limit(None), WAITER_FLOOR_RECENT_ORDERS_DEFAULT)


class TestWaiterFloorRecentOrdersSettingsApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Waiter Floor History Cafe",
            timezone="UTC",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="waiter-floor-hist-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

    def test_settings_get_default_and_put_limit(self) -> None:
        ah = _bearer_headers(self.admin)
        r = self.client.get("/tenant/settings", headers=ah)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(
            r.json().get("waiter_floor_recent_orders_limit"),
            WAITER_FLOOR_RECENT_ORDERS_DEFAULT,
        )

        ok = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"waiter_floor_recent_orders_limit": 10},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json().get("waiter_floor_recent_orders_limit"), 10)

        clamped = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"waiter_floor_recent_orders_limit": 99},
        )
        self.assertEqual(clamped.status_code, 200, clamped.text)
        self.assertEqual(clamped.json().get("waiter_floor_recent_orders_limit"), 20)

        zero = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"waiter_floor_recent_orders_limit": 0},
        )
        self.assertEqual(zero.status_code, 200, zero.text)
        self.assertEqual(zero.json().get("waiter_floor_recent_orders_limit"), 0)

        self.session.refresh(self.tenant)
        self.assertEqual(tenant_waiter_floor_recent_orders_limit(self.tenant), 0)
