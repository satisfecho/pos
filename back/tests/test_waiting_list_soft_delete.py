"""Waiting list soft-delete (#558)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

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


class TestWaitingListSoftDelete(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Waitlist Soft Delete Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="wl-soft-delete-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)
        self.headers = _bearer_headers(self.admin)

    def test_soft_delete_hides_from_list_keeps_row(self) -> None:
        created = self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "Guest Soft",
                "customer_phone": "+34600111222",
                "party_size": 2,
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        entry_id = created.json()["id"]

        listed = self.client.get("/waiting-list", headers=self.headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertTrue(any(r["id"] == entry_id for r in listed.json()))

        deleted = self.client.delete(f"/waiting-list/{entry_id}", headers=self.headers)
        self.assertEqual(deleted.status_code, 200, deleted.text)
        body = deleted.json()
        self.assertIsNotNone(body.get("deleted_at"))
        self.assertEqual(body.get("deleted_by_user_id"), self.admin.id)

        listed2 = self.client.get("/waiting-list", headers=self.headers)
        self.assertEqual(listed2.status_code, 200, listed2.text)
        self.assertFalse(any(r["id"] == entry_id for r in listed2.json()))

        listed_all = self.client.get(
            "/waiting-list", headers=self.headers, params={"active_only": "false"}
        )
        self.assertEqual(listed_all.status_code, 200, listed_all.text)
        self.assertFalse(any(r["id"] == entry_id for r in listed_all.json()))

        row = self.session.exec(
            select(models.WaitingListEntry).where(models.WaitingListEntry.id == entry_id)
        ).first()
        self.assertIsNotNone(row)
        assert row is not None
        self.assertIsNotNone(row.deleted_at)
        self.assertEqual(row.deleted_by_user_id, self.admin.id)

        again = self.client.delete(f"/waiting-list/{entry_id}", headers=self.headers)
        self.assertEqual(again.status_code, 400, again.text)

        status = self.client.put(
            f"/waiting-list/{entry_id}/status",
            headers=self.headers,
            json={"status": "seated"},
        )
        self.assertEqual(status.status_code, 404, status.text)
