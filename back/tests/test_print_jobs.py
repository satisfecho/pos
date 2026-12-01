"""Hardware printing / print jobs API (#317)."""

from __future__ import annotations

import unittest
from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import print_service as print_svc


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestPrintJobs(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.t_a = models.Tenant(name="Print Tenant A")
        self.t_b = models.Tenant(name="Print Tenant B")
        self.session.add(self.t_a)
        self.session.add(self.t_b)
        self.session.commit()
        self.session.refresh(self.t_a)
        self.session.refresh(self.t_b)

        self.owner_a = models.User(
            email="print-owner-a@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner A",
            tenant_id=self.t_a.id,
            role=models.UserRole.owner,
        )
        self.owner_b = models.User(
            email="print-owner-b@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner B",
            tenant_id=self.t_b.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner_a)
        self.session.add(self.owner_b)
        self.session.commit()
        self.session.refresh(self.owner_a)
        self.session.refresh(self.owner_b)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=self.t_a.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        table = models.Table(
            name="T01",
            token="tok-print-a-unique",
            floor_id=floor.id,
            tenant_id=self.t_a.id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=4,
            is_active=False,
        )
        self.session.add(table)
        self.session.commit()
        self.session.refresh(table)

        product = models.Product(
            name="Burger",
            price_cents=1200,
            tenant_id=self.t_a.id,
            category="Main Course",
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)

        order = models.Order(
            tenant_id=self.t_a.id,
            table_id=table.id,
            status=models.OrderStatus.pending,
            customer_name="Guest",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        item = models.OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            quantity=2,
            price_cents=1200,
        )
        self.session.add(item)
        self.session.commit()
        self.order_id = order.id

    def test_create_agent_and_poll_job(self) -> None:
        h = _bearer_headers(self.owner_a)
        r = self.client.post(
            "/tenant/print-agents",
            headers=h,
            json={"device_id": "pi-1", "display_name": "Kitchen Pi"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIn("token", body)
        token = body["token"]
        self.assertTrue(token)

        status = self.client.get("/print-jobs/status", headers=h)
        self.assertEqual(status.status_code, 200)
        self.assertFalse(status.json()["agent_online"])

        hb = self.client.post(
            "/print-agent/heartbeat",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "dry_run": True,
                "agent_version": "1.1",
                "printers": [
                    {
                        "role": "kitchen",
                        "host": "192.168.1.50",
                        "port": 9100,
                        "model": "TM-T20",
                        "source": "KITCHEN_PRINTER_HOST",
                    }
                ],
            },
        )
        self.assertEqual(hb.status_code, 200, hb.text)
        hb_body = hb.json()
        self.assertTrue(hb_body["online"])
        self.assertEqual(hb_body.get("thermal_paper_mm"), 58)
        self.assertEqual(hb_body.get("thermal_paper_columns"), 32)
        self.assertTrue(hb_body.get("last_report", {}).get("dry_run"))
        self.assertEqual(
            hb_body["last_report"]["printers"][0]["host"], "192.168.1.50"
        )

        status2 = self.client.get("/print-jobs/status", headers=h)
        self.assertTrue(status2.json()["agent_online"])

        job_res = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": self.order_id},
        )
        self.assertEqual(job_res.status_code, 200, job_res.text)
        job = job_res.json()["job"]
        self.assertEqual(job["status"], "pending")
        self.assertIn("KITCHEN", job["payload"].get("plain_text", ""))
        self.assertIn("Burger", job["payload"].get("plain_text", ""))
        self.assertRegex(job["payload"].get("printed_at") or "", r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
        self.assertIn("Printed:", job["payload"].get("plain_text", ""))

        claimed = self.client.get(
            "/print-agent/jobs",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(claimed.status_code, 200, claimed.text)
        jobs = claimed.json()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["id"], job["id"])
        self.assertEqual(jobs[0]["status"], "claimed")

        done = self.client.post(
            f"/print-agent/jobs/{job['id']}/complete",
            headers={"Authorization": f"Bearer {token}"},
            json={"status": "done"},
        )
        self.assertEqual(done.status_code, 200, done.text)
        self.assertEqual(done.json()["status"], "done")

    def test_agent_cannot_see_other_tenant_jobs(self) -> None:
        h_a = _bearer_headers(self.owner_a)
        h_b = _bearer_headers(self.owner_b)
        agent_a = self.client.post(
            "/tenant/print-agents",
            headers=h_a,
            json={"device_id": "pi-a"},
        ).json()
        agent_b = self.client.post(
            "/tenant/print-agents",
            headers=h_b,
            json={"device_id": "pi-b"},
        ).json()

        self.client.post(
            "/print-jobs",
            headers=h_a,
            json={
                "job_type": "receipt",
                "payload": {"plain_text": "SECRET-A\n"},
            },
        )
        claimed_b = self.client.get(
            "/print-agent/jobs",
            headers={"Authorization": f"Bearer {agent_b['token']}"},
        )
        self.assertEqual(claimed_b.status_code, 200)
        self.assertEqual(claimed_b.json(), [])

        claimed_a = self.client.get(
            "/print-agent/jobs",
            headers={"Authorization": f"Bearer {agent_a['token']}"},
        )
        self.assertEqual(len(claimed_a.json()), 1)
        self.assertIn("SECRET-A", claimed_a.json()[0]["payload"]["plain_text"])

    def test_unauthenticated_agent_rejected(self) -> None:
        r = self.client.get("/print-agent/jobs")
        self.assertEqual(r.status_code, 401)

    def test_path_saas_exempt_for_print_agent(self) -> None:
        from app.saas_billing import path_is_saas_exempt

        self.assertTrue(path_is_saas_exempt("/print-agent/jobs"))
        self.assertTrue(path_is_saas_exempt("/print-agent/heartbeat"))
        self.assertFalse(path_is_saas_exempt("/print-jobs"))

    def test_hash_token_roundtrip(self) -> None:
        raw = print_svc.generate_agent_token()
        h = print_svc.hash_agent_token(raw)
        self.assertEqual(len(h), 64)
        self.assertEqual(h, print_svc.hash_agent_token(raw))

    def test_precuenta_disclaimer_helpers(self) -> None:
        t = models.Tenant(name="Disc", country_code="ES")
        self.assertTrue(print_svc.precuenta_disclaimer_enabled(t))
        self.assertIn("válido", print_svc.precuenta_disclaimer_text(t))
        t.precuenta_print_disclaimer_mode = "off"
        self.assertFalse(print_svc.precuenta_disclaimer_enabled(t))
        t.precuenta_print_disclaimer_mode = "on"
        t.country_code = "DE"
        self.assertTrue(print_svc.precuenta_disclaimer_enabled(t))
        t.precuenta_print_disclaimer_mode = "auto"
        self.assertFalse(print_svc.precuenta_disclaimer_enabled(t))

    def test_receipt_payload_includes_precuenta_disclaimer_for_es(self) -> None:
        self.t_a.country_code = "ES"
        self.t_a.precuenta_print_disclaimer_mode = "auto"
        self.t_a.default_language = "es"
        self.session.add(self.t_a)
        self.session.commit()

        h = _bearer_headers(self.owner_a)
        job_res = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "receipt", "order_id": self.order_id},
        )
        self.assertEqual(job_res.status_code, 200, job_res.text)
        plain = job_res.json()["job"]["payload"].get("plain_text", "")
        self.assertIn("Documento no válido como factura", plain)
        self.assertIn(
            "Documento no válido como factura",
            job_res.json()["job"]["payload"].get("precuenta_disclaimer", ""),
        )

        kitchen = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": self.order_id},
        )
        self.assertEqual(kitchen.status_code, 200, kitchen.text)
        kplain = kitchen.json()["job"]["payload"].get("plain_text", "")
        self.assertNotIn("válido como factura", kplain)

    def test_receipt_payload_omits_disclaimer_when_off(self) -> None:
        self.t_a.country_code = "ES"
        self.t_a.precuenta_print_disclaimer_mode = "off"
        self.session.add(self.t_a)
        self.session.commit()

        h = _bearer_headers(self.owner_a)
        job_res = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "receipt", "order_id": self.order_id},
        )
        self.assertEqual(job_res.status_code, 200, job_res.text)
        payload = job_res.json()["job"]["payload"]
        self.assertNotIn("válido como factura", payload.get("plain_text", ""))
        self.assertNotIn("precuenta_disclaimer", payload)

    def test_settings_precuenta_disclaimer_mode_roundtrip(self) -> None:
        h = _bearer_headers(self.owner_a)
        r = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"precuenta_print_disclaimer_mode": "on"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("precuenta_print_disclaimer_mode"), "on")
        bad = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"precuenta_print_disclaimer_mode": "maybe"},
        )
        self.assertEqual(bad.status_code, 400)

    def test_thermal_paper_mm_and_test_print(self) -> None:
        h = _bearer_headers(self.owner_a)
        r = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"thermal_paper_mm": 80},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("thermal_paper_mm"), 80)

        agent = self.client.post(
            "/tenant/print-agents",
            headers=h,
            json={"device_id": "pi-test-print"},
        )
        self.assertEqual(agent.status_code, 200, agent.text)
        token = agent.json()["token"]
        self.client.post(
            "/print-agent/heartbeat",
            headers={"Authorization": f"Bearer {token}"},
            json={},
        )

        for role in ("kitchen", "bar", "receipt"):
            tr = self.client.post(
                "/print-jobs/test",
                headers=h,
                json={"printer_role": role},
            )
            self.assertEqual(tr.status_code, 200, tr.text)
            job = tr.json()["job"]
            self.assertEqual(job["printer_role"], role)
            self.assertEqual(job["payload"].get("paper_mm"), 80)
            self.assertEqual(job["payload"].get("paper_columns"), 48)
            self.assertTrue(job["payload"].get("is_test_print"))

        bad_role = self.client.post(
            "/print-jobs/test",
            headers=h,
            json={"printer_role": "patio"},
        )
        self.assertEqual(bad_role.status_code, 400)

    def test_print_agent_version_constant_matches_script(self) -> None:
        from pathlib import Path
        import re

        from app.print_agent_version import EXPECTED_PRINT_AGENT_VERSION

        script = Path(__file__).resolve().parents[2] / "scripts" / "print-agent" / "print_agent.py"
        if not script.is_file():
            # Docker image may not mount scripts/; skip then.
            self.skipTest("print_agent.py not mounted")
        text = script.read_text(encoding="utf-8")
        m = re.search(r'^AGENT_VERSION\s*=\s*"([^"]+)"', text, re.M)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), EXPECTED_PRINT_AGENT_VERSION)

    def test_bridge_status_includes_agent_version_fields(self) -> None:
        h = _bearer_headers(self.owner_a)
        agent = self.client.post(
            "/tenant/print-agents",
            headers=h,
            json={"device_id": "pi-ver"},
        ).json()
        token = agent["token"]
        hb = self.client.post(
            "/print-agent/heartbeat",
            headers={"Authorization": f"Bearer {token}"},
            json={"agent_version": "0.0.1", "dry_run": True, "printers": []},
        )
        self.assertEqual(hb.status_code, 200, hb.text)
        self.assertTrue(hb.json().get("update_available"))
        self.assertIn("update_url", hb.json())
        st = self.client.get("/print-jobs/status", headers=h)
        self.assertEqual(st.status_code, 200, st.text)
        body = st.json()
        self.assertTrue(body.get("update_available"))
        self.assertEqual(body.get("reported_agent_version"), "0.0.1")
        self.assertTrue(body.get("expected_agent_version"))

    def test_thermal_print_protocol_plain_on_jobs(self) -> None:
        h = _bearer_headers(self.owner_a)
        r = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"thermal_print_protocol": "plain"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("thermal_print_protocol"), "plain")
        job = self.client.post(
            "/print-jobs/test",
            headers=h,
            json={"printer_role": "kitchen"},
        )
        self.assertEqual(job.status_code, 200, job.text)
        self.assertEqual(job.json()["job"]["payload"].get("print_protocol"), "plain")
        bad = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"thermal_print_protocol": "pcl"},
        )
        self.assertEqual(bad.status_code, 400)

    def test_pending_job_cap(self) -> None:
        h = _bearer_headers(self.owner_a)
        # Bypass API rate limits by inserting near the cap, then one more via API.
        from app.print_service import MAX_PENDING_JOBS_PER_TENANT

        for i in range(MAX_PENDING_JOBS_PER_TENANT):
            self.session.add(
                models.PrintJob(
                    tenant_id=self.t_a.id,
                    job_type="kitchen",
                    printer_role="kitchen",
                    status="pending",
                    payload={"plain_text": f"cap-{i}\n", "lines": [{"name": "x", "quantity": 1}]},
                )
            )
        self.session.commit()
        r = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "payload": {"plain_text": "overflow\n"}},
        )
        self.assertEqual(r.status_code, 429, r.text)


if __name__ == "__main__":
    unittest.main()
