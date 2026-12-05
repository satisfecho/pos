"""Tenant staff_home_mode (#510)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.staff_home import (
    STAFF_HOME_DASHBOARD,
    STAFF_HOME_TABLES_CANVAS,
    STAFF_HOME_WAITER_FLOOR,
    normalize_staff_home_mode,
    tenant_staff_home_mode,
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


class TestStaffHomeHelpers(PgClientTestCase):
    def test_normalize(self) -> None:
        self.assertEqual(normalize_staff_home_mode(None), STAFF_HOME_DASHBOARD)
        self.assertEqual(normalize_staff_home_mode("TABLES_CANVAS"), STAFF_HOME_TABLES_CANVAS)
        self.assertEqual(normalize_staff_home_mode("WAITER_FLOOR"), STAFF_HOME_WAITER_FLOOR)
        self.assertEqual(normalize_staff_home_mode("weird"), STAFF_HOME_DASHBOARD)
        self.assertEqual(tenant_staff_home_mode(None), STAFF_HOME_DASHBOARD)


class TestStaffHomeSettingsApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Staff Home Cafe",
            timezone="UTC",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="staff-home-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

    def test_settings_get_default_and_put_mode(self) -> None:
        ah = _bearer_headers(self.admin)
        r = self.client.get("/tenant/settings", headers=ah)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("staff_home_mode"), STAFF_HOME_DASHBOARD)

        bad = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"staff_home_mode": "kitchen"},
        )
        self.assertEqual(bad.status_code, 400, bad.text)

        ok = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"staff_home_mode": STAFF_HOME_TABLES_CANVAS},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json().get("staff_home_mode"), STAFF_HOME_TABLES_CANVAS)

        r2 = self.client.get("/tenant/settings", headers=ah)
        self.assertEqual(r2.json().get("staff_home_mode"), STAFF_HOME_TABLES_CANVAS)
        self.session.refresh(self.tenant)
        self.assertEqual(tenant_staff_home_mode(self.tenant), STAFF_HOME_TABLES_CANVAS)

        wf = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"staff_home_mode": STAFF_HOME_WAITER_FLOOR},
        )
        self.assertEqual(wf.status_code, 200, wf.text)
        self.assertEqual(wf.json().get("staff_home_mode"), STAFF_HOME_WAITER_FLOOR)
        self.session.refresh(self.tenant)
        self.assertEqual(tenant_staff_home_mode(self.tenant), STAFF_HOME_WAITER_FLOOR)
