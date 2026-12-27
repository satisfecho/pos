"""Tenant require_staff_otp: enrollment gate and disable blocked (#481)."""

from __future__ import annotations

from datetime import timedelta

import pyotp
from pg_client_mixin import PgClientTestCase

from app import models, security
from app import staff_otp_policy as policy


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestRequireStaffOtp(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Enforce OTP Cafe", require_staff_otp=False)
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.password = "secret-481"
        pwd = security.get_password_hash(self.password)
        secret = pyotp.random_base32()
        self.owner = models.User(
            email="enforce-owner-481@amvara.de",
            hashed_password=pwd,
            full_name="Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
            otp_secret=secret,
            otp_enabled=True,
        )
        self.waiter = models.User(
            email="enforce-waiter-481@amvara.de",
            hashed_password=pwd,
            full_name="Waiter",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
            otp_enabled=False,
            otp_secret=None,
        )
        self.session.add(self.owner)
        self.session.add(self.waiter)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.waiter)
        self.owner_secret = secret

    def test_path_policy(self) -> None:
        self.assertTrue(policy.path_allowed_during_otp_enrollment("/users/me/otp/status"))
        self.assertTrue(policy.path_allowed_during_otp_enrollment("/api/users/me"))
        self.assertTrue(policy.path_allowed_during_otp_enrollment("/internal/validate-staff-ws"))
        self.assertFalse(policy.path_allowed_during_otp_enrollment("/orders"))
        self.assertFalse(policy.path_allowed_during_otp_enrollment("/api/reports/sales"))

    def test_cannot_enable_enforce_without_own_otp(self) -> None:
        self.owner.otp_enabled = False
        self.owner.otp_secret = None
        self.session.add(self.owner)
        self.session.commit()
        r = self.client.put(
            "/tenant/settings",
            headers=_bearer_headers(self.owner),
            json={"require_staff_otp": True},
        )
        self.assertEqual(r.status_code, 400, r.text)

    def test_enable_enforce_and_block_waiter(self) -> None:
        r = self.client.put(
            "/tenant/settings",
            headers=_bearer_headers(self.owner),
            json={"require_staff_otp": True},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.tenant)
        self.assertTrue(self.tenant.require_staff_otp)

        r = self.client.get("/orders", headers=_bearer_headers(self.waiter))
        self.assertEqual(r.status_code, 403, r.text)
        detail = r.json().get("detail")
        code = detail.get("code") if isinstance(detail, dict) else None
        self.assertEqual(code, "otp_enrollment_required", r.text)

        r = self.client.get(
            "/users/me/otp/status", headers=_bearer_headers(self.waiter)
        )
        self.assertEqual(r.status_code, 200, r.text)
        st = r.json()
        self.assertTrue(st.get("require_staff_otp"))
        self.assertTrue(st.get("otp_enrollment_required"))
        self.assertFalse(st.get("can_disable_otp"))

    def test_disable_blocked_when_enforced(self) -> None:
        self.tenant.require_staff_otp = True
        self.session.add(self.tenant)
        self.session.commit()
        r = self.client.post(
            "/users/me/otp/disable",
            headers=_bearer_headers(self.owner),
            json={"password": self.password},
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.session.refresh(self.owner)
        self.assertTrue(self.owner.otp_enabled)

    def test_reset_then_confirm(self) -> None:
        self.tenant.require_staff_otp = True
        self.session.add(self.tenant)
        self.session.commit()
        r = self.client.post(
            "/users/me/otp/reset",
            headers=_bearer_headers(self.owner),
            json={"password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        secret = r.json()["secret"]
        code = pyotp.TOTP(secret).now()
        r = self.client.post(
            "/users/me/otp/confirm",
            headers=_bearer_headers(self.owner),
            json={"code": code},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.session.refresh(self.owner)
        self.assertTrue(self.owner.otp_enabled)
