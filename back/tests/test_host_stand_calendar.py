"""Host-stand multi-day calendar (#579): preferred_date + host-calendar API."""

from __future__ import annotations

from datetime import date, timedelta, time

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


class TestHostStandCalendar(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Host Calendar Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="host-cal-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)
        self.headers = _bearer_headers(self.admin)
        self.today = date.today()
        self.tomorrow = self.today + timedelta(days=1)

    def test_staff_create_with_preferred_date(self) -> None:
        created = self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "Future Guest",
                "customer_phone": "+34600111222",
                "party_size": 2,
                "preferred_date": self.tomorrow.isoformat(),
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        body = created.json()
        self.assertEqual(body["preferred_date"], self.tomorrow.isoformat())

    def test_for_date_filters_waitlist(self) -> None:
        self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "Today Walkin",
                "customer_phone": "+34600111333",
                "party_size": 2,
            },
        )
        self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "Tomorrow Pref",
                "customer_phone": "+34600111444",
                "party_size": 3,
                "preferred_date": self.tomorrow.isoformat(),
            },
        )
        today_list = self.client.get(
            "/waiting-list",
            headers=self.headers,
            params={"for_date": self.today.isoformat()},
        )
        self.assertEqual(today_list.status_code, 200, today_list.text)
        today_names = {r["customer_name"] for r in today_list.json()}
        self.assertIn("Today Walkin", today_names)
        self.assertNotIn("Tomorrow Pref", today_names)

        tom_list = self.client.get(
            "/waiting-list",
            headers=self.headers,
            params={"for_date": self.tomorrow.isoformat()},
        )
        self.assertEqual(tom_list.status_code, 200, tom_list.text)
        tom_names = {r["customer_name"] for r in tom_list.json()}
        self.assertIn("Tomorrow Pref", tom_names)
        self.assertNotIn("Today Walkin", tom_names)

    def test_host_calendar_buckets(self) -> None:
        self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "WL Today",
                "customer_phone": "+34600111555",
                "party_size": 2,
            },
        )
        self.client.post(
            "/waiting-list",
            headers=self.headers,
            json={
                "customer_name": "WL Tomorrow",
                "customer_phone": "+34600111666",
                "party_size": 2,
                "preferred_date": self.tomorrow.isoformat(),
            },
        )
        res = models.Reservation(
            tenant_id=self.tenant.id,
            customer_name="Booked Guest",
            customer_phone="+34600111777",
            reservation_date=self.tomorrow,
            reservation_time=time(20, 0),
            party_size=4,
            status=models.ReservationStatus.booked,
            token="host-cal-tok-1",
        )
        self.session.add(res)
        self.session.commit()

        cal = self.client.get(
            "/reservations/host-calendar",
            headers=self.headers,
            params={
                "from_date": self.today.isoformat(),
                "to_date": self.tomorrow.isoformat(),
            },
        )
        self.assertEqual(cal.status_code, 200, cal.text)
        data = cal.json()
        self.assertEqual(len(data["days"]), 2)
        by_date = {d["date"]: d for d in data["days"]}
        today_day = by_date[self.today.isoformat()]
        tom_day = by_date[self.tomorrow.isoformat()]
        self.assertTrue(today_day["is_today"])
        self.assertEqual(
            {w["customer_name"] for w in today_day["waitlist"]}, {"WL Today"}
        )
        self.assertEqual(
            {w["customer_name"] for w in tom_day["waitlist"]}, {"WL Tomorrow"}
        )
        self.assertEqual(
            {r["customer_name"] for r in tom_day["reservations"]}, {"Booked Guest"}
        )
        self.assertEqual(today_day["reservations"], [])
