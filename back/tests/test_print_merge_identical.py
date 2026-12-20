"""Guest bill merge of identical printed lines (#650)."""

from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import print_service as print_svc
from app.invoice_email import build_order_invoice_html


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestMergeIdenticalGuestLines(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Merge Print Tenant")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.owner = models.User(
            email="merge-print-owner@amvara.de",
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
            token="tok-merge-print-unique",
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
        self.session.add(table)
        self.session.commit()
        self.session.refresh(table)

        burger = models.Product(
            name="Burger",
            price_cents=1200,
            tenant_id=self.tenant.id,
            category="Main Course",
        )
        salad = models.Product(
            name="Salad",
            price_cents=800,
            tenant_id=self.tenant.id,
            category="Main Course",
        )
        self.session.add(burger)
        self.session.add(salad)
        self.session.commit()
        self.session.refresh(burger)
        self.session.refresh(salad)
        self.burger_id = burger.id
        self.salad_id = salad.id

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

        # Two identical burgers (qty 1 each) plus one distinct salad.
        for _ in range(2):
            self.session.add(
                models.OrderItem(
                    order_id=order.id,
                    product_id=burger.id,
                    product_name=burger.name,
                    quantity=1,
                    price_cents=1200,
                    tax_rate_percent=10,
                    tax_amount_cents=109,
                )
            )
        self.session.add(
            models.OrderItem(
                order_id=order.id,
                product_id=salad.id,
                product_name=salad.name,
                quantity=1,
                price_cents=800,
                customization_summary="No onion",
                tax_rate_percent=10,
                tax_amount_cents=73,
            )
        )
        self.session.commit()

    def test_merge_helper_sums_qty_and_keeps_distinct_notes(self) -> None:
        lines = [
            {"product_id": 1, "name": "Burger", "quantity": 1, "price_cents": 1200, "notes": None},
            {"product_id": 1, "name": "Burger", "quantity": 1, "price_cents": 1200, "notes": None},
            {
                "product_id": 1,
                "name": "Burger",
                "quantity": 1,
                "price_cents": 1200,
                "notes": "No onion",
            },
            {"product_id": 2, "name": "Salad", "quantity": 1, "price_cents": 800, "notes": None},
        ]
        merged = print_svc.merge_identical_guest_lines(lines)
        self.assertEqual(len(merged), 3)
        self.assertEqual(merged[0]["quantity"], 2)
        self.assertEqual(merged[1]["notes"], "No onion")
        self.assertEqual(merged[2]["name"], "Salad")

    def test_receipt_merges_identical_lines_kitchen_does_not(self) -> None:
        h = _bearer_headers(self.owner)
        receipt = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "receipt", "order_id": self.order_id},
        )
        self.assertEqual(receipt.status_code, 200, receipt.text)
        r_payload = receipt.json()["job"]["payload"]
        r_lines = r_payload.get("lines") or []
        self.assertEqual(len(r_lines), 2)
        burger = next(ln for ln in r_lines if ln["name"] == "Burger")
        self.assertEqual(burger["quantity"], 2)
        salad = next(ln for ln in r_lines if ln["name"] == "Salad")
        self.assertEqual(salad["quantity"], 1)
        plain = r_payload.get("plain_text") or ""
        self.assertIn("2x Burger", plain)
        self.assertNotIn("1x Burger", plain)
        self.assertIn("1x Salad", plain)
        # Payable total stays on unmerged items: 1200+1200+800 = 3200
        self.assertEqual(r_payload.get("total_cents"), 3200)
        self.assertIn("32.00", plain)

        kitchen = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "kitchen", "order_id": self.order_id},
        )
        self.assertEqual(kitchen.status_code, 200, kitchen.text)
        k_payload = kitchen.json()["job"]["payload"]
        k_lines = k_payload.get("lines") or []
        self.assertEqual(len(k_lines), 3)
        self.assertEqual([ln["name"] for ln in k_lines], ["Burger", "Burger", "Salad"])
        kplain = k_payload.get("plain_text") or ""
        self.assertEqual(kplain.count("1x Burger"), 2)
        self.assertNotIn("2x Burger", kplain)

        stored = self.session.get(models.Order, self.order_id)
        self.session.refresh(stored)
        items = list(stored.items) if hasattr(stored, "items") else []
        if not items:
            from sqlmodel import select

            items = list(
                self.session.exec(
                    select(models.OrderItem).where(models.OrderItem.order_id == self.order_id)
                ).all()
            )
        self.assertEqual(len(items), 3)

    def test_receipt_stays_unmerged_when_setting_off(self) -> None:
        self.tenant.receipt_merge_identical_items = False
        self.session.add(self.tenant)
        self.session.commit()
        h = _bearer_headers(self.owner)
        receipt = self.client.post(
            "/print-jobs",
            headers=h,
            json={"job_type": "receipt", "order_id": self.order_id},
        )
        self.assertEqual(receipt.status_code, 200, receipt.text)
        lines = receipt.json()["job"]["payload"].get("lines") or []
        self.assertEqual(len(lines), 3)
        self.assertEqual(receipt.json()["job"]["payload"].get("total_cents"), 3200)

    def test_settings_roundtrip(self) -> None:
        h = _bearer_headers(self.owner)
        got = self.client.get("/tenant/settings", headers=h)
        self.assertEqual(got.status_code, 200, got.text)
        self.assertTrue(got.json().get("receipt_merge_identical_items"))
        off = self.client.put(
            "/tenant/settings",
            headers=h,
            json={"receipt_merge_identical_items": False},
        )
        self.assertEqual(off.status_code, 200, off.text)
        self.assertFalse(off.json().get("receipt_merge_identical_items"))

    def test_invoice_html_merges_rows_keeps_total(self) -> None:
        order = self.session.get(models.Order, self.order_id)
        from sqlmodel import select

        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == self.order_id)
            ).all()
        )
        _subject, html, text = build_order_invoice_html(
            tenant=self.tenant,
            order=order,
            items=items,
            total_cents=3200,
            subtotal_cents=3200,
        )
        self.assertIn(">2</td>", html)
        self.assertEqual(html.count("Burger"), 1)
        self.assertIn("Salad", html)
        self.assertIn("32.00", html)
        self.assertIn("2 x Burger = 24.00", text)
        self.assertIn("Total", html)

        self.tenant.receipt_merge_identical_items = False
        _s2, html_off, text_off = build_order_invoice_html(
            tenant=self.tenant,
            order=order,
            items=items,
            total_cents=3200,
            subtotal_cents=3200,
        )
        self.assertEqual(html_off.count("Burger"), 2)
        self.assertIn("1 x Burger = 12.00", text_off)

    def test_invoice_html_keeps_same_customization_different_modifiers(self) -> None:
        order = models.Order(
            tenant_id=self.tenant.id,
            status=models.OrderStatus.pending,
            customer_name="Guest",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        for modifiers, tax in (("Add cheese", 109), ("Add bacon", 109)):
            self.session.add(
                models.OrderItem(
                    order_id=order.id,
                    product_id=self.burger_id,
                    product_name="Burger",
                    quantity=1,
                    price_cents=1200,
                    customization_summary="No onion",
                    line_modifiers_summary=modifiers,
                    tax_rate_percent=10,
                    tax_amount_cents=tax,
                )
            )
        self.session.commit()
        from sqlmodel import select

        items = list(
            self.session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == order.id)
            ).all()
        )
        _subject, html, text = build_order_invoice_html(
            tenant=self.tenant,
            order=order,
            items=items,
            total_cents=2400,
            subtotal_cents=2400,
        )
        self.assertEqual(html.count("Burger"), 2)
        self.assertIn("No onion · Add cheese", html)
        self.assertIn("No onion · Add bacon", html)
        self.assertNotIn(">2</td>", html)
        self.assertEqual(text.count("1 x Burger = 12.00"), 2)

        items[1].line_modifiers_summary = "Add cheese"
        self.session.add(items[1])
        self.session.commit()
        _s2, html_same, text_same = build_order_invoice_html(
            tenant=self.tenant,
            order=order,
            items=items,
            total_cents=2400,
            subtotal_cents=2400,
        )
        self.assertEqual(html_same.count("Burger"), 1)
        self.assertIn("No onion · Add cheese", html_same)
        self.assertIn(">2</td>", html_same)
        self.assertIn("2 x Burger = 24.00", text_same)
