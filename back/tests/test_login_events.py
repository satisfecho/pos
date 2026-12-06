"""Shared login-event recording for password and WebAuthn (#552)."""

from __future__ import annotations

from sqlmodel import select

from pg_client_mixin import PgClientTestCase

from app import login_events, models, security
from app import tenant_activity as tenant_activity_svc


class TestLoginEventsShared(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Login Events Cafe")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("secret")
        self.owner = models.User(
            email="login-events-owner@amvara.de",
            hashed_password=pwd,
            full_name="Owner Login Events",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.owner)
        self.session.commit()
        self.session.refresh(self.owner)

    def test_login_scope_label_defaults(self) -> None:
        self.assertEqual(login_events.login_scope_label(self.owner, None), "tenant")
        self.assertEqual(login_events.login_scope_label(self.owner, "provider"), "provider")

    def test_password_and_webauthn_write_comparable_events(self) -> None:
        login_events.record_login_success(
            self.session, self.owner, scope=None, method="password"
        )
        self.session.refresh(self.owner)
        pwd_last = self.owner.last_login_at
        self.assertIsNotNone(pwd_last)

        login_events.record_login_success(
            self.session, self.owner, scope=None, method="webauthn"
        )
        self.session.refresh(self.owner)
        self.assertIsNotNone(self.owner.last_login_at)
        self.assertGreaterEqual(self.owner.last_login_at, pwd_last)

        login_rows = self.session.exec(
            select(models.LoginEvent)
            .where(models.LoginEvent.user_id == self.owner.id)
            .order_by(models.LoginEvent.id)  # type: ignore[arg-type]
        ).all()
        self.assertEqual(len(login_rows), 2)
        for row in login_rows:
            self.assertEqual(row.login_scope, "tenant")
            self.assertEqual(row.tenant_id, self.tenant.id)
            self.assertEqual(row.role, models.UserRole.owner)

        activity = self.session.exec(
            select(models.TenantActivityEvent)
            .where(models.TenantActivityEvent.tenant_id == self.tenant.id)
            .where(models.TenantActivityEvent.action == tenant_activity_svc.ACTION_LOGIN_OK)
            .order_by(models.TenantActivityEvent.id)  # type: ignore[arg-type]
        ).all()
        self.assertEqual(len(activity), 2)
        methods = []
        for evt in activity:
            self.assertEqual(evt.summary, "Login OK (tenant)")
            self.assertIsInstance(evt.payload, dict)
            self.assertEqual(evt.payload.get("scope"), "tenant")
            self.assertEqual(evt.payload.get("role"), "owner")
            self.assertIn("email_hint", evt.payload)
            methods.append(evt.payload.get("method"))
        self.assertEqual(methods, ["password", "webauthn"])
