"""Refresh token rotation and reuse detection (#597)."""

import sys
import unittest
from pathlib import Path

from fastapi import HTTPException
from sqlmodel import select

from pg_client_mixin import PgClientTestCase

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app import models, security


class TestRefreshTokenRotation(PgClientTestCase):
    password = "refresh-secret-9"

    def setUp(self):
        super().setUp()
        self.tenant = models.Tenant(name="Refresh Rotate Cafe")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.user = models.User(
            email="refresh-rotate@amvara.de",
            hashed_password=security.get_password_hash(self.password),
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.user)
        self.session.commit()
        self.session.refresh(self.user)
        self.token_data = {
            "sub": self.user.email,
            "tenant_id": self.user.tenant_id,
            "provider_id": None,
            "token_version": self.user.token_version,
            "is_platform_operator": False,
        }

    def test_rotation_issues_new_refresh_and_rejects_previous(self):
        raw1 = security.issue_refresh_token(self.session, self.user, self.token_data)
        user, raw2 = security.rotate_refresh_token(self.session, raw1)
        self.assertEqual(user.id, self.user.id)
        self.assertNotEqual(raw1, raw2)
        with self.assertRaises(HTTPException) as ctx:
            security.rotate_refresh_token(self.session, raw1)
        self.assertEqual(ctx.exception.status_code, 401)
        with self.assertRaises(HTTPException) as ctx2:
            security.rotate_refresh_token(self.session, raw2)
        self.assertEqual(ctx2.exception.status_code, 401)

    def test_happy_path_chain_then_reuse_kills_family(self):
        raw1 = security.issue_refresh_token(self.session, self.user, self.token_data)
        _, raw2 = security.rotate_refresh_token(self.session, raw1)
        _, raw3 = security.rotate_refresh_token(self.session, raw2)
        self.assertNotEqual(raw2, raw3)
        with self.assertRaises(HTTPException):
            security.rotate_refresh_token(self.session, raw1)
        with self.assertRaises(HTTPException):
            security.rotate_refresh_token(self.session, raw3)

    def test_second_device_family_survives_reuse_on_first(self):
        raw_a = security.issue_refresh_token(self.session, self.user, self.token_data)
        raw_b = security.issue_refresh_token(self.session, self.user, self.token_data)
        _, raw_a2 = security.rotate_refresh_token(self.session, raw_a)
        with self.assertRaises(HTTPException):
            security.rotate_refresh_token(self.session, raw_a)
        _, raw_b2 = security.rotate_refresh_token(self.session, raw_b)
        self.assertNotEqual(raw_b, raw_b2)
        self.assertNotEqual(raw_a2, raw_b2)

    def test_login_and_refresh_set_httponly_cookies(self):
        r = self.client.post(
            "/token",
            data={"username": self.user.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        first = r.cookies.get("refresh_token")
        self.assertTrue(first)
        set_cookies = r.headers.get_list("set-cookie")
        refresh_headers = [h for h in set_cookies if h.lower().startswith("refresh_token=")]
        self.assertTrue(refresh_headers)
        self.assertIn("httponly", refresh_headers[0].lower())
        self.assertIn("samesite=lax", refresh_headers[0].lower())

        r2 = self.client.post("/refresh")
        self.assertEqual(r2.status_code, 200, r2.text)
        second = r2.cookies.get("refresh_token")
        self.assertTrue(second)
        self.assertNotEqual(first, second)

        r3 = self.client.post(
            "/refresh",
            headers={"cookie": f"refresh_token={first}"},
        )
        self.assertEqual(r3.status_code, 401, r3.text)

        r4 = self.client.post(
            "/refresh",
            headers={"cookie": f"refresh_token={second}"},
        )
        self.assertEqual(r4.status_code, 401, r4.text)

    def test_logout_revokes_family(self):
        r = self.client.post(
            "/token",
            data={"username": self.user.email, "password": self.password},
        )
        self.assertEqual(r.status_code, 200, r.text)
        raw = r.cookies.get("refresh_token")
        self.assertTrue(raw)
        out = self.client.post("/logout")
        self.assertEqual(out.status_code, 200, out.text)
        families = self.session.exec(
            select(models.RefreshTokenFamily).where(
                models.RefreshTokenFamily.user_id == self.user.id
            )
        ).all()
        self.assertTrue(families)
        self.assertTrue(all(f.revoked_at is not None for f in families))


if __name__ == "__main__":
    unittest.main()
