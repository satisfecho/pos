"""End-user customer TOTP MFA (#583). Secrets stay on Customer, not User."""
from __future__ import annotations

import unittest

import pyotp
from pg_client_mixin import PgClientTestCase

from app import models, otp_recovery, security


class TestCustomerMfa(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.password = "secretpass1"
        self.email = "customer-mfa@amvara.de"
        self.customer = models.Customer(
            email=self.email,
            hashed_password=security.get_password_hash(self.password),
            full_name="MFA User",
            email_verified=True,
        )
        self.session.add(self.customer)
        self.session.commit()
        self.session.refresh(self.customer)

    def _login_cookie(self) -> dict[str, str]:
        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        token = r.cookies.get("customer_access_token")
        self.assertTrue(token)
        return {"Cookie": f"customer_access_token={token}"}

    def _enable_mfa(self) -> list[str]:
        h = self._login_cookie()
        r = self.client.post("/customer/mfa/setup", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("provisioning_uri", r.json())
        self.session.refresh(self.customer)
        code = pyotp.TOTP(self.customer.otp_secret).now()
        r = self.client.post("/customer/mfa/confirm", headers=h, json={"code": code})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body.get("mfa_enabled"))
        codes = body.get("recovery_codes") or []
        self.assertEqual(len(codes), otp_recovery.RECOVERY_CODE_COUNT)
        return codes

    def test_setup_blocked_until_email_verified(self) -> None:
        self.customer.email_verified = False
        self.session.add(self.customer)
        self.session.commit()
        h = self._login_cookie()
        r = self.client.post("/customer/mfa/setup", headers=h)
        self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(r.json()["detail"]["code"], "customer_mfa_email_unverified")

    def test_login_requires_totp_then_cookie(self) -> None:
        self._enable_mfa()
        self.session.refresh(self.customer)
        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 403, r.text)
        body = r.json()
        self.assertTrue(body.get("require_otp"))
        self.assertTrue(body.get("temp_token"))
        self.assertFalse(r.cookies.get("customer_access_token"))

        totp_code = pyotp.TOTP(self.customer.otp_secret).now()
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": body["temp_token"], "code": totp_code},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("customer_access_token", r.cookies)
        r = self.client.get("/customer/me")
        self.assertEqual(r.status_code, 200, r.text)
        me = r.json()
        self.assertTrue(me.get("mfa_enabled"))
        self.assertNotIn("otp_secret", me)

    def test_recovery_code_once(self) -> None:
        codes = self._enable_mfa()
        recovery = codes[0]
        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        temp = r.json()["temp_token"]
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": temp, "code": recovery},
        )
        self.assertEqual(r.status_code, 200, r.text)

        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        temp2 = r.json()["temp_token"]
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": temp2, "code": recovery},
        )
        self.assertEqual(r.status_code, 401, r.text)

    def test_staff_otp_pending_rejected_on_customer_verify(self) -> None:
        tenant = models.Tenant(name="Staff MFA isolation")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        user = models.User(
            email="staff-otp@amvara.de",
            hashed_password=security.get_password_hash("secretpass1"),
            tenant_id=tenant.id,
            role=models.UserRole.owner,
            otp_enabled=True,
            otp_secret=pyotp.random_base32(),
        )
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        staff_pending = security.create_otp_pending_token(
            {
                "sub": user.email,
                "tenant_id": tenant.id,
                "token_version": user.token_version,
            }
        )
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": staff_pending, "code": pyotp.TOTP(user.otp_secret).now()},
        )
        self.assertEqual(r.status_code, 401, r.text)

    def test_setup_while_enabled_keeps_mfa_and_codes(self) -> None:
        codes = self._enable_mfa()
        self.session.refresh(self.customer)
        live_secret = self.customer.otp_secret
        remaining_before = otp_recovery.unused_customer_recovery_code_count(
            self.session, self.customer.id
        )
        self.assertEqual(remaining_before, len(codes))

        h = self._login_cookie_after_mfa()
        r = self.client.post("/customer/mfa/setup", headers=h)
        self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(r.json()["detail"]["code"], "customer_mfa_already_enabled")

        self.session.refresh(self.customer)
        self.assertTrue(self.customer.otp_enabled)
        self.assertEqual(self.customer.otp_secret, live_secret)
        self.assertEqual(
            otp_recovery.unused_customer_recovery_code_count(self.session, self.customer.id),
            remaining_before,
        )

        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 403, r.text)
        self.assertTrue(r.json().get("require_otp"))

    def test_disable_requires_password(self) -> None:
        self._enable_mfa()
        h = self._login_cookie_after_mfa()
        r = self.client.post("/customer/mfa/disable", headers=h, json={"password": "wrong-pass"})
        self.assertEqual(r.status_code, 400, r.text)
        r = self.client.post(
            "/customer/mfa/disable", headers=h, json={"password": self.password}
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json().get("mfa_enabled"))
        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("customer_access_token", r.cookies)

    def _login_cookie_after_mfa(self) -> dict[str, str]:
        self.session.refresh(self.customer)
        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 403, r.text)
        temp = r.json()["temp_token"]
        code = pyotp.TOTP(self.customer.otp_secret).now()
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": temp, "code": code},
        )
        self.assertEqual(r.status_code, 200, r.text)
        token = r.cookies.get("customer_access_token")
        return {"Cookie": f"customer_access_token={token}"}

    def test_backup_codes_regenerate_invalidates_old(self) -> None:
        old = self._enable_mfa()
        h = self._login_cookie_after_mfa()
        r = self.client.post(
            "/customer/mfa/backup-codes",
            headers=h,
            json={"password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        new_codes = r.json()["recovery_codes"]
        self.assertEqual(len(new_codes), otp_recovery.RECOVERY_CODE_COUNT)
        self.assertNotEqual(set(old), set(new_codes))

        r = self.client.post(
            "/customer/token",
            json={"email": self.email, "password": self.password},
        )
        temp = r.json()["temp_token"]
        r = self.client.post(
            "/customer/mfa/verify",
            json={"temp_token": temp, "code": old[0]},
        )
        self.assertEqual(r.status_code, 401, r.text)


if __name__ == "__main__":
    unittest.main()
