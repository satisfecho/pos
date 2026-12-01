"""Settings → Email sample reservation confirmation send."""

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


class TestTenantReservationConfirmationTestEmail(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        self.owner_email = f"confirm-owner-{suffix}@amvara.de"
        tenant = models.Tenant(
            name="Confirm Preview Co",
            smtp_host="smtp.test.local",
            smtp_port=587,
            smtp_use_tls=True,
            smtp_user="smtp@test.local",
            smtp_password="secret",
            email_from="smtp@test.local",
            reservation_confirmation_email_subject="Saved for {{customer_name}}",
            reservation_confirmation_email_body=(
                "Hello {{customer_name}} at {{restaurant_name}} on {{date}} {{time}} "
                "party {{party_size}}."
            ),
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
            email=f"waiter-confirm-{suffix}@test.local",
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
    def test_owner_can_send_sample_confirmation(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.owner)
        r = self.client.post(
            "/tenant/settings/test-reservation-confirmation-email",
            headers=h,
            json={},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["to_email"], self.owner_email)
        mock_send.assert_awaited_once()
        args = mock_send.await_args
        self.assertEqual(args.args[0], self.owner_email)
        subject = args.args[1]
        html = args.args[2]
        self.assertTrue(subject.startswith("[TEST]"))
        self.assertIn("Alex Sample", subject)
        self.assertIn("Alex Sample", html)
        self.assertIn("Confirm Preview Co", html)
        self.assertIn("19:30", html)
        # Draft must not persist
        tenant = self.session.get(models.Tenant, self.tenant_id)
        assert tenant is not None
        self.assertEqual(tenant.reservation_confirmation_email_subject, "Saved for {{customer_name}}")

    @patch("app.main.email_svc.send_email", new_callable=AsyncMock)
    def test_draft_subject_and_body_used(self, mock_send: AsyncMock):
        mock_send.return_value = True
        h = _bearer_headers(self.owner)
        r = self.client.post(
            "/tenant/settings/test-reservation-confirmation-email",
            headers=h,
            json={
                "subject": "Draft {{restaurant_name}}",
                "body": "Draft body for {{customer_name}} size {{party_size}}",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        args = mock_send.await_args
        subject = args.args[1]
        html = args.args[2]
        self.assertIn("Draft Confirm Preview Co", subject)
        self.assertIn("Draft body for Alex Sample", html)
        self.assertIn("size 4", html)
        tenant = self.session.get(models.Tenant, self.tenant_id)
        assert tenant is not None
        self.assertEqual(tenant.reservation_confirmation_email_subject, "Saved for {{customer_name}}")
        self.assertIn("Hello {{customer_name}}", tenant.reservation_confirmation_email_body or "")

    def test_waiter_forbidden(self):
        h = _bearer_headers(self.waiter)
        r = self.client.post(
            "/tenant/settings/test-reservation-confirmation-email",
            headers=h,
            json={},
        )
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
            r = self.client.post(
                "/tenant/settings/test-reservation-confirmation-email",
                headers=h,
                json={},
            )
        self.assertEqual(r.status_code, 400, r.text)
