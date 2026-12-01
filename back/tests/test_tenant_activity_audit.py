"""Tenant activity audit: login fail, role change, join, owner read API."""

from __future__ import annotations

from datetime import timedelta

from sqlmodel import select

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import tenant_activity as tenant_activity_svc


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestTenantActivityAudit(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Activity Cafe")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.owner = models.User(
            email="activity-owner@amvara.de",
            hashed_password=pwd,
            full_name="Owner Activity",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.admin = models.User(
            email="activity-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin Activity",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="activity-waiter@amvara.de",
            hashed_password=pwd,
            full_name="Waiter Activity",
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
        self.t1 = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="A1",
            token="act-a1",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=2,
            is_active=False,
        )
        self.t2 = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="A2",
            token="act-a2",
            x_position=2,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=2,
            is_active=False,
        )
        self.session.add(self.t1)
        self.session.add(self.t2)
        self.session.commit()
        self.session.refresh(self.t1)
        self.session.refresh(self.t2)

    def test_login_fail_writes_activity(self) -> None:
        r = self.client.post(
            "/token",
            data={"username": self.waiter.email, "password": "wrong-password"},
            params={"tenant_id": self.tenant.id},
        )
        self.assertEqual(r.status_code, 401)
        rows = list(
            self.session.exec(
                select(models.TenantActivityEvent).where(
                    models.TenantActivityEvent.tenant_id == self.tenant.id,
                    models.TenantActivityEvent.action == tenant_activity_svc.ACTION_LOGIN_FAIL,
                )
            ).all()
        )
        self.assertGreaterEqual(len(rows), 1)

    def test_role_change_and_owner_list(self) -> None:
        r = self.client.put(
            f"/users/{self.waiter.id}",
            headers=_bearer_headers(self.owner),
            json={"role": "bartender"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        listed = self.client.get(
            "/tenant/activity-events",
            headers=_bearer_headers(self.owner),
            params={"category": "staff"},
        )
        self.assertEqual(listed.status_code, 200, listed.text)
        actions = [e["action"] for e in listed.json()["events"]]
        self.assertIn(tenant_activity_svc.ACTION_USER_ROLE_CHANGE, actions)

    def test_waiter_forbidden_on_activity_list(self) -> None:
        r = self.client.get("/tenant/activity-events", headers=_bearer_headers(self.waiter))
        self.assertEqual(r.status_code, 403)

    def test_table_join_writes_activity(self) -> None:
        r = self.client.post(
            "/table-groups",
            headers=_bearer_headers(self.admin),
            json={"table_ids": [self.t1.id, self.t2.id]},
        )
        self.assertEqual(r.status_code, 201, r.text)
        rows = list(
            self.session.exec(
                select(models.TenantActivityEvent).where(
                    models.TenantActivityEvent.tenant_id == self.tenant.id,
                    models.TenantActivityEvent.action == tenant_activity_svc.ACTION_TABLE_JOIN,
                )
            ).all()
        )
        self.assertEqual(len(rows), 1)

    def test_request_id_header_echoed(self) -> None:
        r = self.client.get("/health", headers={"X-Request-ID": "test-rid-123"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("x-request-id"), "test-rid-123")

    def test_mask_email(self) -> None:
        self.assertEqual(tenant_activity_svc.mask_email("waiter@amvara.de"), "w***r@amvara.de")
