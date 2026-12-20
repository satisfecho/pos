"""Setup must not clear an already enabled staff OTP (#654)."""
from __future__ import annotations

from datetime import timedelta

import pyotp
from pg_client_mixin import PgClientTestCase

from app import models, otp_recovery, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestOtpSetupAlreadyEnabled(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="OTP setup tenant", address="1 Test St")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant = tenant

        self.password = "otp-setup-secret"
        self.user = models.User(
            email="otp-setup-owner@test.local",
            hashed_password=security.get_password_hash(self.password),
            full_name="OTP Setup Owner",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
            otp_secret=None,
            otp_enabled=False,
        )
        self.session.add(self.user)
        self.session.commit()
        self.session.refresh(self.user)

    def _enable_otp(self) -> list[str]:
        h = _bearer_headers(self.user)
        r = self.client.post("/users/me/otp/setup", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.user)
        code = pyotp.TOTP(self.user.otp_secret).now()
        r = self.client.post("/users/me/otp/confirm", headers=h, json={"code": code})
        self.assertEqual(r.status_code, 200, r.text)
        codes = r.json().get("recovery_codes") or []
        self.assertEqual(len(codes), otp_recovery.RECOVERY_CODE_COUNT)
        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)
        return codes

    def test_first_time_setup_and_pending_retry_ok(self) -> None:
        h = _bearer_headers(self.user)
        r = self.client.post("/users/me/otp/setup", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        first_secret = r.json()["secret"]
        self.session.refresh(self.user)
        self.assertFalse(self.user.otp_enabled)
        self.assertEqual(self.user.otp_secret, first_secret)

        r = self.client.post("/users/me/otp/setup", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.user)
        self.assertFalse(self.user.otp_enabled)
        self.assertTrue(self.user.otp_secret)
        self.assertNotEqual(self.user.otp_secret, first_secret)

    def test_setup_while_enabled_keeps_factor_and_codes(self) -> None:
        codes = self._enable_otp()
        live_secret = self.user.otp_secret
        remaining_before = otp_recovery.unused_recovery_code_count(self.session, self.user.id)
        self.assertEqual(remaining_before, len(codes))

        h = _bearer_headers(self.user)
        r = self.client.post("/users/me/otp/setup", headers=h)
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()["detail"]["code"], "otp_already_enabled")

        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)
        self.assertEqual(self.user.otp_secret, live_secret)
        self.assertEqual(
            otp_recovery.unused_recovery_code_count(self.session, self.user.id),
            remaining_before,
        )

        r = self.client.post(
            "/token",
            data={
                "username": self.user.email,
                "password": self.password,
                "scope": "tenant",
            },
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.assertTrue(r.json().get("require_otp"))

    def test_setup_while_enabled_blocked_when_staff_otp_enforced(self) -> None:
        self._enable_otp()
        live_secret = self.user.otp_secret
        self.tenant.require_staff_otp = True
        self.session.add(self.tenant)
        self.session.commit()

        h = _bearer_headers(self.user)
        r = self.client.post("/users/me/otp/setup", headers=h)
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()["detail"]["code"], "otp_already_enabled")
        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)
        self.assertEqual(self.user.otp_secret, live_secret)

        r = self.client.post(
            "/users/me/otp/disable",
            headers=h,
            json={"password": self.password},
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)

    def test_reset_and_disable_still_require_password(self) -> None:
        self._enable_otp()
        live_secret = self.user.otp_secret
        h = _bearer_headers(self.user)

        r = self.client.post(
            "/users/me/otp/reset",
            headers=h,
            json={"password": "wrong-password"},
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)
        self.assertEqual(self.user.otp_secret, live_secret)

        r = self.client.post(
            "/users/me/otp/disable",
            headers=h,
            json={"password": "wrong-password"},
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.session.refresh(self.user)
        self.assertTrue(self.user.otp_enabled)
        self.assertEqual(self.user.otp_secret, live_secret)
