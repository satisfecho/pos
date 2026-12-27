"""Staff/platform pre-OTP tokens must not act as completed access sessions (#676)."""
from __future__ import annotations

from datetime import timedelta

import pyotp
from pg_client_mixin import PgClientTestCase

from app import models, security


def _pending_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
        "is_platform_operator": user.role == models.UserRole.platform_operator,
    }
    token = security.create_otp_pending_token(data)
    return {"Authorization": f"Bearer {token}"}


class TestOtpPendingTokenIsolation(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="OTP pending isolation")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)

        self.password = "pending-otp-secret"
        secret = pyotp.random_base32()
        self.owner = models.User(
            email="otp-pending-owner@amvara.de",
            hashed_password=security.get_password_hash(self.password),
            full_name="Pending Owner",
            role=models.UserRole.owner,
            tenant_id=tenant.id,
            otp_secret=secret,
            otp_enabled=True,
        )
        self.platform = models.User(
            email="otp-pending-platform@amvara.de",
            hashed_password=security.get_password_hash(self.password),
            full_name="Pending Platform",
            role=models.UserRole.platform_operator,
            tenant_id=None,
            provider_id=None,
            otp_secret=pyotp.random_base32(),
            otp_enabled=True,
        )
        self.session.add(self.owner)
        self.session.add(self.platform)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.platform)

    def _password_login(self, user: models.User, scope: str) -> str:
        r = self.client.post(
            "/token",
            data={
                "username": user.email,
                "password": self.password,
                "scope": scope,
            },
        )
        self.assertEqual(r.status_code, 403, r.text)
        body = r.json()
        self.assertTrue(body.get("require_otp"))
        temp = body.get("temp_token")
        self.assertTrue(temp)
        return temp

    def test_access_token_sets_type_access_unless_caller_set_type(self) -> None:
        staff = security.create_access_token(
            {"sub": self.owner.email, "tenant_id": self.owner.tenant_id},
            expires_delta=timedelta(minutes=5),
        )
        from jose import jwt

        from app.settings import settings

        staff_payload = jwt.decode(
            staff, settings.secret_key, algorithms=[settings.algorithm]
        )
        self.assertEqual(staff_payload.get("type"), security.ACCESS_TOKEN_TYPE)

        customer = security.create_access_token(
            {
                "sub": "c@amvara.de",
                "customer_id": 1,
                "type": "customer",
            },
            expires_delta=timedelta(minutes=5),
        )
        customer_payload = jwt.decode(
            customer, settings.secret_key, algorithms=[settings.algorithm]
        )
        self.assertEqual(customer_payload.get("type"), "customer")

    def test_pending_token_rejected_on_profile_and_privileged_staff_routes(self) -> None:
        temp = self._password_login(self.owner, "tenant")
        headers = {"Authorization": f"Bearer {temp}"}

        r = self.client.get("/users/me", headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIsNone(r.json())

        r = self.client.get("/users/me/otp/status", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)

        r = self.client.get("/ws-token", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)

        r = self.client.get("/tenant/settings", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)

    def test_otp_completion_still_issues_working_access_token(self) -> None:
        temp = self._password_login(self.owner, "tenant")
        code = pyotp.TOTP(self.owner.otp_secret).now()
        r = self.client.post("/token/otp", json={"temp_token": temp, "code": code})
        self.assertEqual(r.status_code, 200, r.text)
        token = r.cookies.get("access_token")
        self.assertTrue(token)

        headers = {"Authorization": f"Bearer {token}"}
        r = self.client.get("/users/me", headers=headers)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("email"), self.owner.email)

        r = self.client.get("/users/me/otp/status", headers=headers)
        self.assertEqual(r.status_code, 200, r.text)

    def test_legacy_access_token_without_type_still_authenticates(self) -> None:
        from datetime import datetime, timezone

        from jose import jwt

        from app.settings import settings

        raw = jwt.encode(
            {
                "sub": self.owner.email,
                "tenant_id": self.owner.tenant_id,
                "token_version": self.owner.token_version,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
            },
            settings.secret_key,
            algorithm=settings.algorithm,
        )
        r = self.client.get(
            "/users/me/otp/status",
            headers={"Authorization": f"Bearer {raw}"},
        )
        self.assertEqual(r.status_code, 200, r.text)

    def test_platform_pending_token_rejected_on_platform_me(self) -> None:
        temp = self._password_login(self.platform, "platform")
        headers = {"Authorization": f"Bearer {temp}"}

        r = self.client.get("/platform/me", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)

        r = self.client.get("/users/me/otp/status", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)

        code = pyotp.TOTP(self.platform.otp_secret).now()
        r = self.client.post("/token/otp", json={"temp_token": temp, "code": code})
        self.assertEqual(r.status_code, 200, r.text)
        token = r.cookies.get("access_token")
        self.assertTrue(token)
        r = self.client.get(
            "/platform/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("email"), self.platform.email)

    def test_staff_pending_rejected_on_customer_me(self) -> None:
        r = self.client.get("/customer/me", headers=_pending_headers(self.owner))
        self.assertEqual(r.status_code, 401, r.text)

    def test_customer_pending_rejected_on_staff_routes(self) -> None:
        token = security.create_customer_otp_pending_token(
            {"sub": "cust-pending@amvara.de", "customer_id": 1, "token_version": 0}
        )
        headers = {"Authorization": f"Bearer {token}"}
        r = self.client.get("/users/me/otp/status", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)
        r = self.client.get("/customer/me", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)
