"""GET /users/me omits credential material for authenticated staff (#582)."""
from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security

_SECRET_KEYS = (
    "hashed_password",
    "otp_secret",
    "email_verification_code_hash",
    "feature_digest_unsub_token",
)

_PUBLIC_KEYS = ("id", "email", "full_name", "role", "tenant_id", "provider_id")


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestUsersMeCredentialExclusion(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="Users me 582")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)

        self.owner = models.User(
            email="users-me-582@amvara.de",
            hashed_password=security.get_password_hash("secret-582"),
            full_name="Owner 582",
            role=models.UserRole.owner,
            tenant_id=tenant.id,
            otp_secret="JBSWY3DPEHPK3PXP",
            otp_enabled=True,
            email_verification_code_hash="a" * 64,
            feature_digest_unsub_token="b" * 32,
        )
        self.session.add(self.owner)
        self.session.commit()
        self.session.refresh(self.owner)

    def test_authenticated_users_me_omits_credential_fields(self) -> None:
        r = self.client.get("/users/me", headers=_bearer_headers(self.owner))
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIsInstance(body, dict)
        for key in _SECRET_KEYS:
            self.assertNotIn(key, body)
        for key in _PUBLIC_KEYS:
            self.assertIn(key, body)
        self.assertEqual(body["email"], "users-me-582@amvara.de")
        self.assertEqual(body["id"], self.owner.id)
        self.assertEqual(body["role"], models.UserRole.owner.value)
        self.assertEqual(set(body.keys()), set(_PUBLIC_KEYS))

    def test_anonymous_users_me_still_null(self) -> None:
        r = self.client.get("/users/me")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json())
