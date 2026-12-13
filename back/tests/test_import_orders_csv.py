"""Tests for historical orders CSV migration import (#589)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

from app import models, security
from app.orders_csv_import import (
    build_preview,
    confirm_import,
    migration_external_order_ref,
    parse_orders_csv,
)
from app.seeds import import_orders_csv as cli

SAMPLE_CSV = """external_ref,ordered_at,table,customer_name,payment_method,product_name,quantity,unit_price,notes
LEGACY-1001,2024-06-15T20:15:00Z,T01,Maria,cash,Paella,2,12.50,Sample
LEGACY-1001,2024-06-15T20:15:00Z,T01,Maria,cash,Wine,1,4.00,Sample
LEGACY-1002,2024-07-01,T01,,terminal,Burger,1,9.90,
"""

INVALID_CSV = """external_ref,ordered_at,product_name,quantity,unit_price
,2024-06-15,Paella,1,10
LEGACY-X,not-a-date,Paella,1,10
LEGACY-Y,2024-06-15,Missing Product,1,10
"""


class TestParseOrdersCsv(unittest.TestCase):
    def test_groups_lines_by_external_ref(self):
        items = parse_orders_csv(SAMPLE_CSV)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].external_ref, "LEGACY-1001")
        self.assertEqual(len(items[0].lines), 2)
        self.assertEqual(items[0].lines[0].product_name, "Paella")
        self.assertEqual(items[0].lines[0].unit_price_cents, 1250)
        self.assertEqual(items[1].external_ref, "LEGACY-1002")

    def test_aliases(self):
        text = "order_ref,date,mesa,producto,qty,precio\nA1,2024-01-02,T01,Soup,2,3.5\n"
        items = parse_orders_csv(text)
        self.assertEqual(items[0].external_ref, "A1")
        self.assertEqual(items[0].table, "T01")
        self.assertEqual(items[0].lines[0].unit_price_cents, 350)

    def test_missing_column(self):
        with self.assertRaises(ValueError) as ctx:
            parse_orders_csv("ordered_at,product_name,quantity\n2024-01-01,X,1\n")
        self.assertIn("missing_external_ref_column", str(ctx.exception))

    def test_unknown_column(self):
        with self.assertRaises(ValueError) as ctx:
            parse_orders_csv(
                "external_ref,ordered_at,product_name,quantity,sku\nA,2024-01-01,X,1,Z\n"
            )
        self.assertIn("unknown_csv_columns", str(ctx.exception))


class TestImportOrdersCsvPipeline(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="Orders CSV Tenant")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id
        self.owner = models.User(
            email="orders-csv-owner@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant_id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        floor = models.Floor(tenant_id=self.tenant_id, name="Main")
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        table = models.Table(
            tenant_id=self.tenant_id, name="T01", seat_count=4, floor_id=floor.id
        )
        self.session.add(table)
        for name, cents in (("Paella", 1250), ("Wine", 400), ("Burger", 990)):
            self.session.add(
                models.Product(
                    tenant_id=self.tenant_id,
                    name=name,
                    price_cents=cents,
                    category="Main Course",
                )
            )
        self.session.commit()

    def test_preview_and_confirm_creates_paid_orders(self):
        items = parse_orders_csv(SAMPLE_CSV)
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.invalid, 0)
        self.assertEqual(preview.summary.create, 2)

        result = confirm_import(self.session, self.tenant_id, preview.items)
        self.assertEqual(result.created, 2)

        orders = self.session.exec(
            select(models.Order).where(models.Order.tenant_id == self.tenant_id)
        ).all()
        self.assertEqual(len(orders), 2)
        for o in orders:
            self.assertEqual(o.status, models.OrderStatus.paid)
            self.assertIsNotNone(o.paid_at)
            self.assertTrue((o.external_order_ref or "").startswith("migration:"))
            # No fiscal documents
            fiscals = self.session.exec(
                select(models.FiscalInvoice).where(models.FiscalInvoice.order_id == o.id)
            ).all()
            self.assertEqual(fiscals, [])

        # Table must not be locked as open by import
        table = self.session.exec(
            select(models.Table).where(
                models.Table.tenant_id == self.tenant_id, models.Table.name == "T01"
            )
        ).first()
        self.assertIsNotNone(table)
        self.assertIsNone(getattr(table, "active_order_id", None))

        items_o1 = self.session.exec(
            select(models.OrderItem).where(
                models.OrderItem.order_id
                == next(
                    o.id
                    for o in orders
                    if o.external_order_ref == migration_external_order_ref("LEGACY-1001")
                )
            )
        ).all()
        self.assertEqual(len(items_o1), 2)
        self.assertTrue(all(i.status == models.OrderItemStatus.delivered for i in items_o1))

        # Idempotent re-import skips
        preview2 = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview2.summary.create, 0)
        self.assertEqual(preview2.summary.skip, 2)
        result2 = confirm_import(self.session, self.tenant_id, preview2.items)
        self.assertEqual(result2.created, 0)
        self.assertEqual(
            len(
                self.session.exec(
                    select(models.Order).where(models.Order.tenant_id == self.tenant_id)
                ).all()
            ),
            2,
        )

    def test_preview_marks_invalid(self):
        items = parse_orders_csv(INVALID_CSV)
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.invalid, 3)
        self.assertEqual(preview.summary.valid, 0)

    def test_cli_dry_run_and_apply(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
            fh.write(SAMPLE_CSV)
            path = Path(fh.name)
        try:
            code = cli.run(
                tenant_id=self.tenant_id, csv_path=path, apply=False, session=self.session
            )
            self.assertEqual(code, 0)
            self.assertEqual(
                len(
                    self.session.exec(
                        select(models.Order).where(models.Order.tenant_id == self.tenant_id)
                    ).all()
                ),
                0,
            )
            code2 = cli.run(
                tenant_id=self.tenant_id, csv_path=path, apply=True, session=self.session
            )
            self.assertEqual(code2, 0)
            self.assertEqual(
                len(
                    self.session.exec(
                        select(models.Order).where(models.Order.tenant_id == self.tenant_id)
                    ).all()
                ),
                2,
            )
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
