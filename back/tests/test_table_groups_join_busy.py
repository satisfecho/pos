"""POST /table-groups: allow expanding one live party onto free tables."""

from __future__ import annotations

import uuid
from datetime import date, time, timedelta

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


class TestTableGroupsJoinBusy(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        suffix = uuid.uuid4().hex[:10]
        tenant = models.Tenant(name=f"Join Busy {suffix}")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id

        owner = models.User(
            email=f"join-busy-{suffix}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(owner)
        self.session.commit()
        self.session.refresh(owner)
        self.owner = owner
        self.headers = _bearer_headers(owner)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=tenant.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.floor_id = floor.id

        self.busy = self._make_table("Busy4", is_active=True)
        self.free = self._make_table("Free2", is_active=False)
        self.other_busy = self._make_table("OtherBusy", is_active=True)

    def _make_table(self, name: str, *, is_active: bool) -> models.Table:
        t = models.Table(
            name=name,
            token=f"tok-{name.lower()}-{uuid.uuid4().hex[:8]}",
            floor_id=self.floor_id,
            tenant_id=self.tenant_id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rectangle",
            width=80,
            height=80,
            seat_count=4,
            is_active=is_active,
        )
        self.session.add(t)
        self.session.commit()
        self.session.refresh(t)
        return t

    def test_join_active_table_with_free_partner(self) -> None:
        r = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, self.free.id]},
        )
        self.assertEqual(r.status_code, 201, r.text)
        gid = r.json()["id"]
        self.session.refresh(self.busy)
        self.session.refresh(self.free)
        self.assertEqual(self.busy.table_group_id, gid)
        self.assertEqual(self.free.table_group_id, gid)

    def test_join_open_order_table_with_free_partner(self) -> None:
        self.busy.is_active = False
        self.session.add(self.busy)
        self.session.add(
            models.Order(
                table_id=self.busy.id,
                tenant_id=self.tenant_id,
                status=models.OrderStatus.preparing,
            )
        )
        self.session.commit()
        r = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, self.free.id]},
        )
        self.assertEqual(r.status_code, 201, r.text)

    def test_reject_two_active_tables(self) -> None:
        r = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, self.other_busy.id]},
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIn("occupied", r.json()["detail"].lower())

    def test_join_anyway_two_active_tables(self) -> None:
        r = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={
                "table_ids": [self.busy.id, self.other_busy.id],
                "allow_multiple_occupied": True,
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        gid = r.json()["id"]
        self.session.refresh(self.busy)
        self.session.refresh(self.other_busy)
        self.assertEqual(self.busy.table_group_id, gid)
        self.assertEqual(self.other_busy.table_group_id, gid)
        # Orders / sessions are not merged by join; both tables stay active parties.
        self.assertTrue(self.busy.is_active)
        self.assertTrue(self.other_busy.is_active)

    def test_expand_existing_group_with_free_tables(self) -> None:
        r1 = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, self.free.id]},
        )
        self.assertEqual(r1.status_code, 201, r1.text)
        gid = r1.json()["id"]
        free3 = self._make_table("Free3", is_active=False)
        free4 = self._make_table("Free4", is_active=False)
        r2 = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, free3.id, free4.id]},
        )
        self.assertEqual(r2.status_code, 201, r2.text)
        self.assertEqual(r2.json()["id"], gid)
        self.session.refresh(free3)
        self.session.refresh(free4)
        self.assertEqual(free3.table_group_id, gid)
        self.assertEqual(free4.table_group_id, gid)
        self.assertEqual(sorted(r2.json()["table_ids"]), sorted([self.busy.id, self.free.id, free3.id, free4.id]))

    def test_reject_merge_two_groups(self) -> None:
        free_a = self._make_table("FreeA", is_active=False)
        free_b = self._make_table("FreeB", is_active=False)
        free_c = self._make_table("FreeC", is_active=False)
        free_d = self._make_table("FreeD", is_active=False)
        r1 = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [free_a.id, free_b.id]},
        )
        r2 = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [free_c.id, free_d.id]},
        )
        self.assertEqual(r1.status_code, 201, r1.text)
        self.assertEqual(r2.status_code, 201, r2.text)
        r3 = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [free_a.id, free_c.id]},
        )
        self.assertEqual(r3.status_code, 400, r3.text)
        self.assertIn("merge", r3.json()["detail"].lower())

    def test_reject_booked_free_partner(self) -> None:
        self.session.add(
            models.Reservation(
                tenant_id=self.tenant_id,
                table_id=self.free.id,
                customer_name="Later Guest",
                customer_phone="+34600000000",
                party_size=2,
                reservation_date=date.today() + timedelta(days=1),
                reservation_time=time(19, 0),
                status=models.ReservationStatus.booked,
                token=f"tok-booked-{uuid.uuid4().hex[:8]}",
            )
        )
        self.session.commit()
        r = self.client.post(
            "/table-groups",
            headers=self.headers,
            json={"table_ids": [self.busy.id, self.free.id]},
        )
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIn("booked", r.json()["detail"].lower())
