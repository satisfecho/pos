"""Reports payment-method totals from payment legs (#470)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestReportsPaymentMethod(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Payment Method Reports Cafe")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.admin = models.User(
            email="reports-pay-470@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

        floor = models.Floor(tenant_id=self.tenant.id, name="Main", sort_order=0)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        self.table = models.Table(
            tenant_id=self.tenant.id,
            floor_id=floor.id,
            name="T-PM",
            token="pm-reports-t1",
            x_position=0,
            y_position=0,
            rotation=0,
            shape="rect",
            width=1,
            height=1,
            seat_count=4,
            is_active=True,
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        self.main = models.Product(
            tenant_id=self.tenant.id,
            name="Steak",
            price_cents=2000,
            category="Mains",
        )
        self.drink = models.Product(
            tenant_id=self.tenant.id,
            name="Wine",
            price_cents=1000,
            category="Drinks",
        )
        self.session.add(self.main)
        self.session.add(self.drink)
        self.session.commit()
        self.session.refresh(self.main)
        self.session.refresh(self.drink)

    def test_split_legs_attribute_amounts_not_order_level_split(self) -> None:
        now = datetime.now(timezone.utc)
        order = models.Order(
            tenant_id=self.tenant.id,
            table_id=self.table.id,
            status=models.OrderStatus.paid,
            session_id="pm-split",
            paid_at=now,
            payment_method="split",
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)

        i1 = models.OrderItem(
            order_id=order.id,
            product_id=self.main.id,
            product_name=self.main.name,
            quantity=1,
            price_cents=2000,
            status=models.OrderItemStatus.delivered,
        )
        i2 = models.OrderItem(
            order_id=order.id,
            product_id=self.drink.id,
            product_name=self.drink.name,
            quantity=1,
            price_cents=1000,
            status=models.OrderItemStatus.delivered,
        )
        self.session.add(i1)
        self.session.add(i2)
        self.session.commit()
        self.session.refresh(i1)
        self.session.refresh(i2)

        cash = models.OrderPayment(
            tenant_id=self.tenant.id,
            order_id=order.id,
            amount_cents=2000,
            payment_method="cash",
            paid_at=now,
        )
        card = models.OrderPayment(
            tenant_id=self.tenant.id,
            order_id=order.id,
            amount_cents=1000,
            payment_method="terminal",
            paid_at=now,
        )
        self.session.add(cash)
        self.session.add(card)
        self.session.commit()
        self.session.refresh(cash)
        self.session.add(
            models.OrderPaymentItem(
                tenant_id=self.tenant.id,
                order_payment_id=cash.id,
                order_item_id=i1.id,
                amount_cents=2000,
            )
        )
        self.session.add(
            models.OrderPaymentItem(
                tenant_id=self.tenant.id,
                order_payment_id=card.id,
                order_item_id=i2.id,
                amount_cents=1000,
            )
        )
        self.session.commit()

        day = now.date().isoformat()
        h = _bearer_headers(self.admin)
        r = self.client.get(
            f"/reports/sales?from_date={day}&to_date={day}",
            headers=h,
        )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        methods = {row["payment_method"]: row for row in data["by_payment_method"]}
        self.assertNotIn("split", methods)
        self.assertEqual(methods["cash"]["amount_cents"], 2000)
        self.assertEqual(methods["terminal"]["amount_cents"], 1000)

        daily = {
            (row["date"], row["payment_method"]): row["amount_cents"]
            for row in data["by_payment_method_daily"]
        }
        self.assertEqual(daily[(day, "cash")], 2000)
        self.assertEqual(daily[(day, "terminal")], 1000)

        by_cat = {
            (row["payment_method"], row["category"]): row["amount_cents"]
            for row in data["by_payment_method_and_category"]
        }
        self.assertEqual(by_cat[("cash", "Mains")], 2000)
        self.assertEqual(by_cat[("terminal", "Drinks")], 1000)

        by_table = {
            (row["payment_method"], row["table_name"]): row["amount_cents"]
            for row in data["by_payment_method_and_table"]
        }
        self.assertEqual(by_table[("cash", "T-PM")], 2000)
        self.assertEqual(by_table[("terminal", "T-PM")], 1000)

        xlsx = self.client.get(
            f"/reports/export?from_date={day}&to_date={day}&format=xlsx",
            headers=h,
        )
        self.assertEqual(xlsx.status_code, 200, xlsx.text)
        self.assertIn(
            "spreadsheetml",
            xlsx.headers.get("content-type", ""),
        )

        csv_r = self.client.get(
            f"/reports/export?from_date={day}&to_date={day}&format=csv&report=payment_method",
            headers=h,
        )
        self.assertEqual(csv_r.status_code, 200, csv_r.text)
        body = csv_r.content.decode("utf-8-sig")
        self.assertIn("cash", body)
        self.assertIn("terminal", body)
        self.assertNotIn(",split,", body)
