"""Waiter service-run checklist (#555)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.service_run import DEFAULT_DINNER_STEPS, tenant_service_run_enabled


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestServiceRunApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Service Run Cafe", timezone="UTC")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="service-run-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.waiter = models.User(
            email="service-run-waiter@amvara.de",
            hashed_password=pwd,
            full_name="Waiter W",
            role=models.UserRole.waiter,
            tenant_id=self.tenant.id,
        )
        self.floor = models.Floor(tenant_id=self.tenant.id, name="Main")
        self.session.add(self.admin)
        self.session.add(self.waiter)
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(self.admin)
        self.session.refresh(self.waiter)
        self.session.refresh(self.floor)

        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            name="T55",
            token="svc-run-tok-555",
            seat_count=4,
            is_active=True,
            activated_at=datetime.now(timezone.utc),
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

    def test_enable_seed_and_done(self) -> None:
        self.assertFalse(tenant_service_run_enabled(self.tenant))
        ah = _bearer_headers(self.admin)
        wh = _bearer_headers(self.waiter)

        r = self.client.get("/tenant/service-run", headers=ah)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json().get("service_run_enabled"))
        self.assertEqual(r.json().get("flows"), [])

        put = self.client.put(
            "/tenant/service-run",
            headers=ah,
            json={"service_run_enabled": True},
        )
        self.assertEqual(put.status_code, 200, put.text)
        body = put.json()
        self.assertTrue(body.get("service_run_enabled"))
        self.assertIsNotNone(body.get("service_run_default_flow_id"))
        self.assertEqual(len(body.get("flows") or []), 1)
        flow = body["flows"][0]
        self.assertEqual(flow["name"], "Dinner")
        self.assertEqual(len(flow["steps"]), len(DEFAULT_DINNER_STEPS))

        get_state = self.client.get(
            f"/tables/{self.table.id}/service-run", headers=wh
        )
        self.assertEqual(get_state.status_code, 200, get_state.text)
        state = get_state.json()
        self.assertTrue(state.get("enabled"))
        self.assertEqual(state.get("current_step_key"), "welcome")
        self.assertTrue(state.get("visit_active"))

        done = self.client.post(
            f"/tables/{self.table.id}/service-run/steps/welcome",
            headers=wh,
            json={"status": "done"},
        )
        self.assertEqual(done.status_code, 200, done.text)
        after = done.json()
        self.assertEqual(after.get("current_step_key"), "settle")
        last = after.get("last_event") or {}
        self.assertEqual(last.get("status"), "done")
        self.assertEqual(last.get("step_key"), "welcome")
        self.assertEqual(last.get("fulfilled_by_user_id"), self.waiter.id)

        # Required step cannot be skipped
        bad = self.client.post(
            f"/tables/{self.table.id}/service-run/steps/settle",
            headers=wh,
            json={"status": "skipped"},
        )
        self.assertEqual(bad.status_code, 400, bad.text)

        # Advance to close (optional) and skip
        for key in ("settle", "take_order", "check_back", "beverage_round", "dessert"):
            resp = self.client.post(
                f"/tables/{self.table.id}/service-run/steps/{key}",
                headers=wh,
                json={"status": "done"},
            )
            self.assertEqual(resp.status_code, 200, resp.text)

        skip_close = self.client.post(
            f"/tables/{self.table.id}/service-run/steps/close",
            headers=wh,
            json={"status": "skipped", "note": "guest left early"},
        )
        self.assertEqual(skip_close.status_code, 200, skip_close.text)
        final = skip_close.json()
        self.assertIsNone(final.get("current_step_key"))
        self.assertEqual((final.get("last_event") or {}).get("status"), "skipped")
