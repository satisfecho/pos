"""Staff WebSocket session lookup honours token_version (#681)."""
from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security


def _access_headers(user: models.User, token_version: int | None = None) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version if token_version is None else token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestStaffWsTokenVersion(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="WS revocation tenant")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)

        self.user = models.User(
            email="ws-revoke-owner@amvara.de",
            hashed_password=security.get_password_hash("ws-revoke-secret"),
            full_name="WS Owner",
            role=models.UserRole.owner,
            tenant_id=tenant.id,
        )
        self.session.add(self.user)
        self.session.commit()
        self.session.refresh(self.user)

    def test_current_token_validates_for_staff_ws(self) -> None:
        r = self.client.post(
            "/internal/validate-staff-ws",
            headers=_access_headers(self.user),
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body.get("valid"))
        self.assertEqual(body.get("tenant_id"), self.user.tenant_id)

    def test_version_mismatch_rejected_on_http_and_staff_ws(self) -> None:
        stale = _access_headers(self.user)
        self.user.token_version = (self.user.token_version or 0) + 1
        self.session.add(self.user)
        self.session.commit()
        self.session.refresh(self.user)

        ws = self.client.post("/internal/validate-staff-ws", headers=stale)
        self.assertEqual(ws.status_code, 401, ws.text)

        http = self.client.get("/users/me/otp/status", headers=stale)
        self.assertEqual(http.status_code, 401, http.text)

        fresh = _access_headers(self.user)
        ws_ok = self.client.post("/internal/validate-staff-ws", headers=fresh)
        self.assertEqual(ws_ok.status_code, 200, ws_ok.text)
        http_ok = self.client.get("/users/me/otp/status", headers=fresh)
        self.assertEqual(http_ok.status_code, 200, http_ok.text)

    def test_missing_user_rejected(self) -> None:
        token = security.create_access_token(
            {
                "sub": "deleted-staff@amvara.de",
                "tenant_id": self.user.tenant_id,
                "token_version": 0,
            },
            expires_delta=timedelta(minutes=10),
        )
        r = self.client.post(
            "/internal/validate-staff-ws",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(r.status_code, 401, r.text)

    def test_otp_pending_rejected(self) -> None:
        pending = security.create_otp_pending_token(
            {
                "sub": self.user.email,
                "tenant_id": self.user.tenant_id,
                "token_version": self.user.token_version,
            }
        )
        r = self.client.post(
            "/internal/validate-staff-ws",
            headers={"Authorization": f"Bearer {pending}"},
        )
        self.assertEqual(r.status_code, 401, r.text)

    def test_deleted_user_rejected(self) -> None:
        headers = _access_headers(self.user)
        self.session.delete(self.user)
        self.session.commit()
        r = self.client.post("/internal/validate-staff-ws", headers=headers)
        self.assertEqual(r.status_code, 401, r.text)
        http = self.client.get("/users/me/otp/status", headers=headers)
        self.assertEqual(http.status_code, 401, http.text)
