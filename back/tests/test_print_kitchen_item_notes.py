"""Kitchen/bar tickets include OrderItem.notes (#679)."""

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


class TestKitchenTicketItemNotes(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Kitchen Notes Tenant",
            kitchen_ticket_layout="classic",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.owner = models.User(
            email="kitchen-notes-owner@amvara.de",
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
            token="tok-kitchen-notes-unique",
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
        self.session.add(burger)
        self.session.commit()
        self.session.refresh(burger)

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
                notes="  no onion please  ",
            )
        )
        self.session.commit()

    def _enqueue(self, *, job_type: str, role: str | None = None) -> dict:
        body: dict = {"job_type": job_type, "order_id": self.order_id}
        if role:
            body["printer_role"] = role
        r = self.client.post("/print-jobs", headers=_bearer_headers(self.owner), json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["job"]["payload"]

    def test_kitchen_item_notes_helper_trims_and_keeps_modifiers(self) -> None:
        item = models.OrderItem(
            order_id=self.order_id,
            product_id=1,
            product_name="Burger",
            quantity=1,
            price_cents=1200,
            notes="  well done  ",
            customization_summary="Medium",
            line_modifiers_summary="No pickle",
        )
        self.assertEqual(print_svc.receipt_item_notes(item), "Medium · No pickle")
        self.assertEqual(
            print_svc.kitchen_item_notes(item),
            "Medium · No pickle · well done",
        )
        item.notes = "   "
        item.customization_summary = None
        item.line_modifiers_summary = None
        self.assertIsNone(print_svc.kitchen_item_notes(item))

    def test_classic_and_compact_kitchen_and_bar_include_item_comment(self) -> None:
        classic = self._enqueue(job_type="kitchen")
        self.assertEqual(classic.get("kitchen_layout"), "classic")
        classic_notes = (classic.get("lines") or [{}])[0].get("notes")
        self.assertEqual(classic_notes, "no onion please")
        self.assertIn("no onion please", classic.get("plain_text") or "")

        bar = self._enqueue(job_type="kitchen", role="bar")
        self.assertIn("no onion please", bar.get("plain_text") or "")
        self.assertEqual((bar.get("lines") or [{}])[0].get("notes"), "no onion please")

        self.tenant.kitchen_ticket_layout = "compact"
        self.session.add(self.tenant)
        self.session.commit()

        compact = self._enqueue(job_type="kitchen")
        self.assertEqual(compact.get("kitchen_layout"), "compact")
        self.assertEqual(
            (compact.get("lines") or [{}])[0].get("notes"),
            "no onion please",
        )
        self.assertIn("no onion please", compact.get("plain_text") or "")

        compact_bar = self._enqueue(job_type="kitchen", role="bar")
        self.assertIn("no onion please", compact_bar.get("plain_text") or "")

        receipt = self._enqueue(job_type="receipt")
        receipt_notes = (receipt.get("lines") or [{}])[0].get("notes")
        self.assertFalse(receipt_notes)
        self.assertNotIn("no onion please", receipt.get("plain_text") or "")
