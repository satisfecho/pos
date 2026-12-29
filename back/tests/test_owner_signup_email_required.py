"""Owner signup requires a mailbox and must not leave ownerless tenants (#655)."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app import models, security


class TestOwnerSignupEmailRequired(PgClientTestCase):
    def _stamp(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    def test_register_rejects_missing_email(self) -> None:
        r = self.client.post(
            "/register",
            params={
                "tenant_name": f"No Email Cafe {self._stamp()}",
                "password": "secretpass1",
            },
        )
        self.assertEqual(r.status_code, 422, r.text)

    def test_register_rejects_blank_email(self) -> None:
        stamp = self._stamp()
        name = f"Blank Email Cafe {stamp}"
        r = self.client.post(
            "/register",
            params={
                "tenant_name": name,
                "email": "   ",
                "password": "secretpass1",
            },
        )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "invalid_email")
        leftover = self.session.exec(
            select(models.Tenant).where(models.Tenant.name == name)
        ).first()
        self.assertIsNone(leftover)

    def test_register_invalid_phone_does_not_leave_tenant(self) -> None:
        stamp = self._stamp()
        name = f"Bad Phone Cafe {stamp}"
        email = f"owner-bad-phone-{stamp}@amvara.de"
        r = self.client.post(
            "/register",
            params={
                "tenant_name": name,
                "email": email,
                "password": "secretpass1",
                "phone": "not-a-phone",
            },
        )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "invalid_phone")
        leftover_tenant = self.session.exec(
            select(models.Tenant).where(models.Tenant.name == name)
        ).first()
        leftover_user = self.session.exec(
            select(models.User).where(models.User.email == email)
        ).first()
        self.assertIsNone(leftover_tenant)
        self.assertIsNone(leftover_user)

    @patch(
        "app.owner_signup.email_svc.send_owner_signup_verification_email",
        new_callable=AsyncMock,
        return_value=True,
    )
    @patch("app.owner_signup.email_svc.smtp_credentials_configured", return_value=True)
    def test_register_creates_owner_email_without_restaurant_profile_email(
        self, _smtp, _send
    ) -> None:
        stamp = self._stamp()
        email = f"owner-profile-{stamp}@amvara.de"
        r = self.client.post(
            "/register",
            params={
                "tenant_name": f"Profile Email Cafe {stamp}",
                "email": email,
                "password": "secretpass1",
                "full_name": "Owner Profile",
                "phone": "+491701234567",
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        tenant_id = r.json()["tenant_id"]
        self.session.expire_all()
        tenant = self.session.get(models.Tenant, tenant_id)
        owner = self.session.exec(
            select(models.User).where(
                models.User.tenant_id == tenant_id,
                models.User.role == models.UserRole.owner,
            )
        ).first()
        self.assertIsNotNone(tenant)
        self.assertIsNotNone(owner)
        assert tenant is not None and owner is not None
        self.assertEqual(owner.email, email)
        self.assertFalse((tenant.email or "").strip())

    @patch(
        "app.owner_signup.email_svc.send_owner_signup_verification_email",
        new_callable=AsyncMock,
        return_value=True,
    )
    @patch("app.owner_signup.email_svc.smtp_credentials_configured", return_value=True)
    def test_register_duplicate_email_does_not_create_second_tenant(
        self, _smtp, _send
    ) -> None:
        stamp = self._stamp()
        email = f"owner-dup-{stamp}@amvara.de"
        name = f"Dup Cafe {stamp}"
        first = self.client.post(
            "/register",
            params={
                "tenant_name": name,
                "email": email,
                "password": "secretpass1",
            },
        )
        self.assertEqual(first.status_code, 201, first.text)
        second = self.client.post(
            "/register",
            params={
                "tenant_name": name,
                "email": email,
                "password": "secretpass1",
            },
        )
        self.assertEqual(second.status_code, 400, second.text)
        detail = second.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "email_already_registered")
        self.session.expire_all()
        tenants = self.session.exec(
            select(models.Tenant).where(models.Tenant.name == name)
        ).all()
        owners = self.session.exec(
            select(models.User).where(models.User.email == email)
        ).all()
        self.assertEqual(len(tenants), 1)
        self.assertEqual(len(owners), 1)

    def test_passkey_signup_options_rejects_blank_email(self) -> None:
        with patch(
            "app.webauthn_auth.settings.webauthn_origins",
            "http://127.0.0.1:4202,http://localhost:4202",
        ):
            r = self.client.post(
                "/webauthn/signup/options",
                json={
                    "tenant_name": f"Passkey Blank {self._stamp()}",
                    "email": "",
                },
                headers={"Origin": "http://127.0.0.1:4202"},
            )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "invalid_email")

    def test_platform_detail_shows_owner_email_when_restaurant_email_empty(self) -> None:
        stamp = self._stamp()
        owner_email = f"owner-shown-{stamp}@amvara.de"
        operator = models.User(
            email=f"platform-ops-{stamp}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Ops",
            role=models.UserRole.platform_operator,
            tenant_id=None,
            provider_id=None,
            email_verified=True,
        )
        tenant = models.Tenant(name=f"Shown Owner Cafe {stamp}", email=None)
        self.session.add(operator)
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        owner = models.User(
            email=owner_email,
            hashed_password=security.get_password_hash("secret"),
            full_name="Shown Owner",
            role=models.UserRole.owner,
            tenant_id=tenant.id,
            email_verified=True,
        )
        self.session.add(owner)
        self.session.commit()

        token = security.create_access_token(
            {
                "sub": operator.email,
                "tenant_id": None,
                "provider_id": None,
                "token_version": operator.token_version,
                "is_platform_operator": True,
            },
            expires_delta=timedelta(minutes=30),
        )
        r = self.client.get(
            f"/platform/tenants/{tenant.id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("owner_email"), owner_email)
        self.assertFalse((body.get("tenant_email") or "").strip())


if __name__ == "__main__":
    unittest.main()
