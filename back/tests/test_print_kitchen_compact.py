"""Compact kitchen ticket layout (#674)."""

from __future__ import annotations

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


class TestCompactKitchenTickets(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Compact Print Kitchen",
            address="Long Street 12, Demo City",
            tax_id="TAX-DEMO",
            kitchen_ticket_layout="classic",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.owner = models.User(
            email="compact-print-owner@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner",
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        self.session.commit()
        self.session.refresh(self.owner)

        floor = models.Floor(name="Main", sort_order=0, tenant_id=self.tenant.id)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        table = models.Table(
            name="T01",
            token="tok-compact-print-unique",
            floor_id=floor.id,
            tenant_id=self.tenant.id,
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=4,
            is_active=False,
        )
        takeaway = models.Table(
            name="Take away",
            token="tok-compact-takeaway-unique",
            floor_id=floor.id,
            tenant_id=self.tenant.id,
            x_position=1,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=1,
            is_active=False,
        )
        self.session.add(table)
        self.session.add(takeaway)
        self.session.commit()
        self.session.refresh(table)
        self.session.refresh(takeaway)
        self.table_id = table.id
        self.takeaway_id = takeaway.id

        burger = models.Product(
            name="Burger",
            price_cents=1200,
            tenant_id=self.tenant.id,
            category="Main Course",
        )
        canned = models.Product(
            name="Canned soda",
            price_cents=200,
            tenant_id=self.tenant.id,
            category="Beverages",
            skip_kitchen=True,
        )
        self.session.add(burger)
        self.session.add(canned)
        self.session.commit()
        self.session.refresh(burger)
        self.session.refresh(canned)

        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=table.id,
            status=models.OrderStatus.pending,
            customer_name="Guest",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.order_id = order.id
        self.session.add(
            models.OrderItem(
                order_id=order.id,
                product_id=burger.id,
                product_name=burger.name,
                quantity=1,
                price_cents=1200,
            )
        )
        self.session.add(
            models.OrderItem(
                order_id=order.id,
                product_id=burger.id,
                product_name=burger.name,
                quantity=1,
                price_cents=1200,
            )
        )
        self.session.add(
            models.OrderItem(
                order_id=order.id,
                product_id=canned.id,
                product_name=canned.name,
                quantity=1,
                price_cents=200,
            )
        )
        self.session.commit()

    def _enqueue_kitchen(self, *, role: str = "kitchen") -> dict:
        h = _bearer_headers(self.owner)
        r = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": self.order_id, "printer_role": role},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["job"]["payload"]

    def test_default_is_classic_and_setting_roundtrip(self) -> None:
        h = _bearer_headers(self.owner)
        got = self.client.get("/tenant/settings", headers=h)
        self.assertEqual(got.status_code, 200, got.text)
        self.assertEqual(got.json().get("kitchen_ticket_layout"), "classic")
        status = self.client.get("/print-jobs/status", headers=h)
        self.assertEqual(status.status_code, 200, status.text)
        self.assertEqual(status.json().get("kitchen_ticket_layout"), "classic")

        bad = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"kitchen_ticket_layout": "tiny"},
        )
        self.assertEqual(bad.status_code, 400)

        on = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"kitchen_ticket_layout": "compact"},
        )
        self.assertEqual(on.status_code, 200, on.text)
        self.assertEqual(on.json().get("kitchen_ticket_layout"), "compact")

    def test_classic_and_compact_kitchen_payloads(self) -> None:
        classic = self._enqueue_kitchen()
        classic_plain = classic.get("plain_text") or ""
        self.assertEqual(classic.get("kitchen_layout"), "classic")
        self.assertIn("Compact Print Kitchen", classic_plain)
        self.assertIn("Order #", classic_plain)
        self.assertIn("Customer:", classic_plain)
        self.assertIn("Printed:", classic_plain)
        self.assertEqual(classic_plain.count("1x Burger"), 2)
        self.assertNotIn("Canned soda", classic_plain)
        self.assertNotIn("2x Burger", classic_plain)

        self.tenant.kitchen_ticket_layout = "compact"
        self.session.add(self.tenant)
        self.session.commit()

        compact = self._enqueue_kitchen()
        compact_plain = compact.get("plain_text") or ""
        self.assertEqual(compact.get("kitchen_layout"), "compact")
        self.assertLess(len(compact_plain), len(classic_plain))
        self.assertIn("KITCHEN", compact_plain)
        self.assertIn("T01", compact_plain)
        self.assertIn(f"#{self.order_id}", compact_plain)
        self.assertEqual(compact_plain.count("1x Burger"), 2)
        self.assertNotIn("Canned soda", compact_plain)
        self.assertNotIn("Compact Print Kitchen", compact_plain)
        self.assertNotIn("Tax ID:", compact_plain)
        self.assertNotIn("Customer:", compact_plain)
        self.assertNotIn("Order #", compact_plain)
        self.assertTrue(any(ch.isdigit() for ch in compact_plain))

        bar = self._enqueue_kitchen(role="bar")
        self.assertIn("BAR", bar.get("plain_text") or "")
        self.assertEqual(bar.get("station_label"), "BAR")

        receipt = self.client.post(
            "/print-jobs",
            headers=_bearer_headers(self.owner),
            json={"job_type": "receipt", "order_id": self.order_id},
        )
        self.assertEqual(receipt.status_code, 200, receipt.text)
        rplain = receipt.json()["job"]["payload"].get("plain_text") or ""
        self.assertIn("RECEIPT", rplain)
        self.assertIn("Compact Print Kitchen", rplain)
        self.assertIn("TOTAL", rplain)

    def test_compact_takeaway_delivery_and_test_jobs(self) -> None:
        self.tenant.kitchen_ticket_layout = "compact"
        self.session.add(self.tenant)
        self.session.commit()

        takeaway_order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.takeaway_id,
            status=models.OrderStatus.pending,
            customer_name="Pickup",
        )
        self.session.add(takeaway_order)
        self.session.commit()
        self.session.refresh(takeaway_order)
        from sqlmodel import select

        burger = self.session.exec(
            select(models.Product).where(
                models.Product.tenant_id == self.tenant.id,
                models.Product.name == "Burger",
            )
        ).first()
        self.assertIsNotNone(burger)
        self.session.add(
            models.OrderItem(
                order_id=takeaway_order.id,
                product_id=burger.id,
                product_name="Burger",
                quantity=1,
                price_cents=1200,
            )
        )
        self.session.commit()

        h = _bearer_headers(self.owner)
        tw = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": takeaway_order.id},
        )
        self.assertEqual(tw.status_code, 200, tw.text)
        self.assertIn("Takeaway", tw.json()["job"]["payload"].get("plain_text") or "")

        delivery = models.Order(
            tenant_id=self.tenant.id,
            table_id=None,
            status=models.OrderStatus.pending,
            customer_name="Rider",
            order_channel=models.OrderChannel.satisfecho_delivery,
        )
        self.session.add(delivery)
        self.session.commit()
        self.session.refresh(delivery)
        self.session.add(
            models.OrderItem(
                order_id=delivery.id,
                product_id=burger.id,
                product_name="Burger",
                quantity=1,
                price_cents=1200,
            )
        )
        self.session.commit()
        dv = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": delivery.id},
        )
        self.assertEqual(dv.status_code, 200, dv.text)
        self.assertIn("Delivery", dv.json()["job"]["payload"].get("plain_text") or "")

        test_k = self.client.post(
            "/print-jobs/test",
            headers=h,
            json={"printer_role": "kitchen"},
        )
        self.assertEqual(test_k.status_code, 200, test_k.text)
        tplain = test_k.json()["job"]["payload"].get("plain_text") or ""
        self.assertIn("KITCHEN TEST", tplain)
        self.assertIn("#TEST", tplain)
        self.assertNotIn("Paper:", tplain)

        test_r = self.client.post(
            "/print-jobs/test",
            headers=h,
            json={"printer_role": "receipt"},
        )
        self.assertEqual(test_r.status_code, 200, test_r.text)
        rplain = test_r.json()["job"]["payload"].get("plain_text") or ""
        self.assertIn("RECEIPT TEST", rplain)
        self.assertIn("Paper:", rplain)

    def test_compact_lines_fit_58mm(self) -> None:
        lines = print_svc.build_compact_kitchen_plain_lines(
            station="KITCHEN",
            printed_at="2026-12-26 18:23",
            place="Terrace-Window-Table-Name-Too-Long",
            short_order="#12345",
            lines=[{"name": "Very long plated dish name for wrap", "quantity": 1, "notes": "no onion please extra"}],
            width=32,
        )
        for line in lines:
            if line:
                self.assertLessEqual(len(line), 32)
        self.assertEqual(print_svc.thermal_paper_columns(58), 32)
        self.assertEqual(print_svc.thermal_paper_columns(80), 48)
