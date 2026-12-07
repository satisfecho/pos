"""Waiting list Seat requires a validated table (#561)."""

from __future__ import annotations

from datetime import timedelta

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


class TestWaitingListSeatTable(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Waitlist Seat Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="wl-seat-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.table = models.Table(
            name="T-WL-01",
            seat_count=4,
            tenant_id=self.tenant.id,
            token="wl-seat-t01",
        )
        self.small = models.Table(
            name="T-WL-02",
            seat_count=2,
            tenant_id=self.tenant.id,
            token="wl-seat-t02",
        )
        self.session.add(self.table)
        self.session.add(self.small)
        self.session.commit()
        self.session.refresh(self.admin)
        self.session.refresh(self.table)
        self.session.refresh(self.small)
        self.headers = _bearer_headers(self.admin)

    def _create_entry(self, party_size: int = 3) -> int:
        created = self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "Guest Seat",
                "customer_phone": "+34600999888",
                "party_size": party_size,
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        return created.json()["id"]

    def test_seat_requires_table_id(self) -> None:
        entry_id = self._create_entry()
        res = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "seated"},
        )
        self.assertEqual(res.status_code, 400, res.text)

    def test_seat_with_table_persists_binding(self) -> None:
        entry_id = self._create_entry(party_size=3)
        res = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "seated", "table_id": self.table.id},
        )
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["status"], "seated")
        self.assertEqual(body["table_id"], self.table.id)
        self.assertIsNotNone(body.get("seated_at"))

    def test_seat_rejects_undersized_table(self) -> None:
        entry_id = self._create_entry(party_size=4)
        res = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "seated", "table_id": self.small.id},
        )
        self.assertEqual(res.status_code, 400, res.text)

    def test_seat_rejects_cancelled(self) -> None:
        entry_id = self._create_entry()
        cancel = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(cancel.status_code, 200, cancel.text)
        res = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "seated", "table_id": self.table.id},
        )
        self.assertEqual(res.status_code, 400, res.text)
