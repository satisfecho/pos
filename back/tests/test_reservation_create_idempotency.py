"""Reservation create Idempotency-Key ledger (#572)."""

from __future__ import annotations

from datetime import date, timedelta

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


class TestReservationCreateIdempotency(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Idem Book Cafe",
            timezone="UTC",
            opening_hours='{"monday":{"open":"09:00","close":"23:00","closed":false},'
            '"tuesday":{"open":"09:00","close":"23:00","closed":false},'
            '"wednesday":{"open":"09:00","close":"23:00","closed":false},'
            '"thursday":{"open":"09:00","close":"23:00","closed":false},'
            '"friday":{"open":"09:00","close":"23:00","closed":false},'
            '"saturday":{"open":"09:00","close":"23:00","closed":false},'
            '"sunday":{"open":"09:00","close":"23:00","closed":false}}',
        )
        self.other = models.Tenant(name="Other Idem Cafe")
        self.session.add(self.tenant)
        self.session.add(self.other)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.session.refresh(self.other)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="idem-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.other_admin = models.User(
            email="idem-other@amvara.de",
            hashed_password=pwd,
            full_name="Other",
            role=models.UserRole.admin,
            tenant_id=self.other.id,
        )
        self.session.add(self.admin)
        self.session.add(self.other_admin)
        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(self.admin)
        self.session.refresh(self.other_admin)
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T1",
            token="idem-t1-token",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=8,
            is_active=True,
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

    def _future_date(self) -> str:
        return (date.today() + timedelta(days=7)).isoformat()

    def _public_body(self, **overrides) -> dict:
        body = {
            "tenant_id": self.tenant.id,
            "customer_name": "Guest Idem",
            "customer_phone": "+34612345901",
            "reservation_date": self._future_date(),
            "reservation_time": "20:00",
            "party_size": 2,
        }
        body.update(overrides)
        return body

    def test_public_create_replay_same_key_same_reservation(self) -> None:
        key = "public-idem-key-0001"
        headers = {"Idempotency-Key": key}
        r1 = self.client.post("/reservations", json=self._public_body(), headers=headers)
        self.assertEqual(r1.status_code, 200, r1.text)
        d1 = r1.json()
        rid = d1["id"]
        token = d1["token"]

        r2 = self.client.post("/reservations", json=self._public_body(), headers=headers)
        self.assertEqual(r2.status_code, 200, r2.text)
        d2 = r2.json()
        self.assertEqual(d2["id"], rid)
        self.assertEqual(d2["token"], token)

        rows = list(
            self.session.exec(
                select(models.Reservation).where(
                    models.Reservation.tenant_id == self.tenant.id,
                    models.Reservation.customer_name == "Guest Idem",
                )
            ).all()
        )
        self.assertEqual(len(rows), 1)

    def test_same_key_different_payload_conflict(self) -> None:
        key = "public-idem-key-conflict"
        headers = {"Idempotency-Key": key}
        r1 = self.client.post("/reservations", json=self._public_body(), headers=headers)
        self.assertEqual(r1.status_code, 200, r1.text)

        r2 = self.client.post(
            "/reservations",
            json=self._public_body(party_size=4, customer_phone="+34612345902"),
            headers=headers,
        )
        self.assertEqual(r2.status_code, 409, r2.text)

    def test_staff_create_body_idempotency_key(self) -> None:
        h = _bearer_headers(self.admin)
        key = "staff-body-key-0001"
        body = {
            "customer_name": "Staff Guest",
            "customer_phone": "+34612345903",
            "reservation_date": self._future_date(),
            "reservation_time": "19:00",
            "party_size": 2,
            "idempotency_key": key,
        }
        r1 = self.client.post("/reservations", json=body, headers=h)
        self.assertEqual(r1.status_code, 200, r1.text)
        rid = r1.json()["id"]

        r2 = self.client.post("/reservations", json=body, headers=h)
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["id"], rid)

    def test_keys_are_tenant_scoped(self) -> None:
        key = "shared-across-tenants-01"
        # Seed other tenant capacity
        floor = models.Floor(tenant_id=self.other.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        table = models.Table(
            tenant_id=self.other.id,
            floor_id=floor.id,
            name="T1",
            token="idem-other-t1",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=8,
            is_active=True,
        )
        self.session.add(table)
        self.other.timezone = "UTC"
        self.other.opening_hours = self.tenant.opening_hours
        self.session.add(self.other)
        self.session.commit()

        r1 = self.client.post(
            "/reservations",
            json=self._public_body(),
            headers={"Idempotency-Key": key},
        )
        self.assertEqual(r1.status_code, 200, r1.text)

        r2 = self.client.post(
            "/reservations",
            json={
                "tenant_id": self.other.id,
                "customer_name": "Other Guest",
                "customer_phone": "+34612345904",
                "reservation_date": self._future_date(),
                "reservation_time": "20:00",
                "party_size": 2,
            },
            headers={"Idempotency-Key": key},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertNotEqual(r1.json()["id"], r2.json()["id"])

    def test_invalid_key_rejected(self) -> None:
        r = self.client.post(
            "/reservations",
            json=self._public_body(),
            headers={"Idempotency-Key": "short"},
        )
        self.assertEqual(r.status_code, 400, r.text)

    def test_without_key_still_creates(self) -> None:
        r = self.client.post("/reservations", json=self._public_body(customer_phone="+34612345905"))
        self.assertEqual(r.status_code, 200, r.text)

    def test_agent_client_helper_same_key_replays(self) -> None:
        """ReservationAgentClient must reuse Idempotency-Key so retries do not double-book (#573)."""
        from urllib.parse import urlparse

        from app.reservation_agent_client import ReservationAgentClient

        class _TestClientSession:
            def __init__(self, tc):
                self._tc = tc

            def post(self, url, json=None, timeout=None, headers=None):
                path = urlparse(url).path
                if path.startswith("/api/"):
                    path = path[4:]
                raw = self._tc.post(path, json=json, headers=headers or {})

                class _Resp:
                    def __init__(self, r):
                        self.status_code = r.status_code
                        self.text = r.text
                        self.ok = 200 <= r.status_code < 300

                    def json(self):
                        return raw.json()

                return _Resp(raw)

        client = ReservationAgentClient(
            "http://pos.test/api",
            tenant_id=self.tenant.id,
            session=_TestClientSession(self.client),
        )
        key = "agent-client-idem-573-01"
        body_kw = dict(
            customer_name="Agent Idem Guest",
            customer_phone="+34612345906",
            reservation_date=self._future_date(),
            reservation_time="20:00",
            party_size=2,
            idempotency_key=key,
        )
        first = client.create_reservation(**body_kw)
        second = client.create_reservation(**body_kw)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["token"], second["token"])
        rows = list(
            self.session.exec(
                select(models.Reservation).where(
                    models.Reservation.tenant_id == self.tenant.id,
                    models.Reservation.customer_name == "Agent Idem Guest",
                )
            ).all()
        )
        self.assertEqual(len(rows), 1)
