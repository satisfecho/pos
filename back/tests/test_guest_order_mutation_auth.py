"""Guest quantity / remove / cancel require dine-in PIN and reject paid orders (#684)."""
import unittest
from datetime import datetime, timezone

from pg_client_mixin import PgClientTestCase

from app import models
from app.main import _sign_staff_menu_token


class TestGuestOrderMutationAuth(PgClientTestCase):
    def setUp(self):
        super().setUp()
        self.tenant = models.Tenant(name="Guest Mutation Auth")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.floor = models.Floor(name="Main", tenant_id=self.tenant.id)
        self.session.add(self.floor)
        self.session.commit()

        self.table = models.Table(
            name="T01",
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            is_active=True,
            order_pin="4829",
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.product = models.Product(
            name="Soup",
            price_cents=800,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.product)
        self.session.commit()
        self.session.refresh(self.product)

        self.guest_session = "guest-session-684"
        self.pin = "4829"

    def _place_dine_in(self):
        response = self.client.post(
            f"/menu/{self.table.token}/order",
            json={
                "items": [{"product_id": self.product.id, "quantity": 2}],
                "session_id": self.guest_session,
                "pin": self.pin,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        order_id = response.json()["order_id"]
        current = self.client.get(
            f"/menu/{self.table.token}/order",
            params={"session_id": self.guest_session},
        )
        self.assertEqual(current.status_code, 200, current.text)
        item_id = current.json()["order"]["items"][0]["id"]
        return order_id, item_id

    def test_dine_in_mutation_without_pin_rejected(self):
        order_id, item_id = self._place_dine_in()

        put = self.client.put(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            json={"quantity": 3},
            params={"session_id": self.guest_session},
        )
        self.assertEqual(put.status_code, 403)
        self.assertIn("PIN required", put.json()["detail"])

        delete_item = self.client.delete(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            params={"session_id": self.guest_session},
        )
        self.assertEqual(delete_item.status_code, 403)

        cancel = self.client.delete(
            f"/menu/{self.table.token}/order/{order_id}",
            params={"session_id": self.guest_session},
        )
        self.assertEqual(cancel.status_code, 403)

    def test_dine_in_mutation_with_pin_allowed_while_pending(self):
        order_id, item_id = self._place_dine_in()
        params = {"session_id": self.guest_session, "pin": self.pin}

        put = self.client.put(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            json={"quantity": 4},
            params=params,
        )
        self.assertEqual(put.status_code, 200, put.text)
        self.assertEqual(put.json()["new_quantity"], 4)

        cancel = self.client.delete(
            f"/menu/{self.table.token}/order/{order_id}",
            params=params,
        )
        self.assertEqual(cancel.status_code, 200, cancel.text)

    def test_staff_access_skips_pin_on_dine_in_mutation(self):
        order_id, item_id = self._place_dine_in()
        staff_access = _sign_staff_menu_token(self.table.token)

        put = self.client.put(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            json={"quantity": 3},
            params={"session_id": self.guest_session, "staff_access": staff_access},
        )
        self.assertEqual(put.status_code, 200, put.text)

    def test_paid_order_guest_mutation_rejected(self):
        order_id, item_id = self._place_dine_in()
        order = self.session.get(models.Order, order_id)
        self.assertIsNotNone(order)
        order.status = models.OrderStatus.paid
        order.paid_at = datetime.now(timezone.utc)
        self.session.add(order)
        self.session.commit()

        params = {"session_id": self.guest_session, "pin": self.pin}
        put = self.client.put(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            json={"quantity": 5},
            params=params,
        )
        self.assertEqual(put.status_code, 400)
        self.assertIn("paid", put.json()["detail"].lower())

        cancel = self.client.delete(
            f"/menu/{self.table.token}/order/{order_id}",
            params=params,
        )
        self.assertEqual(cancel.status_code, 400)

        self.session.refresh(order)
        self.assertEqual(order.status, models.OrderStatus.paid)

    def test_completed_order_guest_remove_rejected(self):
        order_id, item_id = self._place_dine_in()
        order = self.session.get(models.Order, order_id)
        self.assertIsNotNone(order)
        order.status = models.OrderStatus.completed
        order.paid_at = datetime.now(timezone.utc)
        self.session.add(order)
        self.session.commit()

        delete_item = self.client.delete(
            f"/menu/{self.table.token}/order/{order_id}/items/{item_id}",
            params={"session_id": self.guest_session, "pin": self.pin},
        )
        self.assertEqual(delete_item.status_code, 400)


if __name__ == "__main__":
    unittest.main()
