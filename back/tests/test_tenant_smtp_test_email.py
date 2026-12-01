"""Settings → Email SMTP test send endpoint."""

from __future__ import annotations

import uuid
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from pg_client_mixin import PgClientTestCase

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


class TestTenantSmtpTestEmail(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        self.owner_email = f"smtp-owner-{suffix}@amvara.de"
        tenant = models.Tenant(
            name="SMTP Test Co",
            smtp_host="smtp.test.local",
            smtp_port=587,
            smtp_use_tls=True,
            smtp_user="smtp@test.local",
            smtp_password="secret",
            email_from="smtp@test.local",
        )
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id
        self.owner = models.User(
            email=self.owner_email,
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant_id,
            role=models.UserRole.owner,
        )
        self.waiter = models.User(
            email=f"waiter-smtp-{suffix}@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Waiter",
            tenant_id=self.tenant_id,
            role=models.UserRole.waiter,
        )
        self.session.add(self.owner)
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.waiter)

    @patch("app.main.email_svc.send_email", new_callable=AsyncMock)
    def test_owner_can_send_test_email(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.owner)
        r = self.client.post("/tenant/settings/test-email", headers=h, json={})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["to_email"], self.owner_email)
        mock_send.assert_awaited_once()
        args = mock_send.await_args
        self.assertEqual(args.args[0], self.owner_email)
        self.assertIn("SMTP test", args.args[1])

    @patch("app.main.email_svc.send_email", new_callable=AsyncMock)
    def test_optional_to_email_override(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.owner)
        override = "ralf.roeber@amvara.de"
        r = self.client.post(
            "/tenant/settings/test-email",
            headers=h,
            json={"to_email": override},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["to_email"], override)

    def test_waiter_forbidden(self):
        h = _bearer_headers(self.waiter)
        r = self.client.post("/tenant/settings/test-email", headers=h, json={})
        self.assertIn(r.status_code, (401, 403), r.text)

    def test_missing_smtp_returns_400(self):
        tenant = self.session.get(models.Tenant, self.tenant_id)
        assert tenant is not None
        tenant.smtp_user = None
        tenant.smtp_password = None
        self.session.add(tenant)
        self.session.commit()
        h = _bearer_headers(self.owner)
        with patch("app.main.email_svc.smtp_credentials_configured", return_value=False):
            r = self.client.post("/tenant/settings/test-email", headers=h, json={})
        self.assertEqual(r.status_code, 400, r.text)

    @patch("app.main.email_svc.send_email", new_callable=AsyncMock)
    def test_send_failure_returns_502(self, mock_send: AsyncMock):
        mock_send.return_value = False
        h = _bearer_headers(self.owner)
        r = self.client.post("/tenant/settings/test-email", headers=h, json={})
        self.assertEqual(r.status_code, 502, r.text)
