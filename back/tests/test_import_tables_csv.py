"""Tests for tables CSV migration import (#467)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

from app import models, security
from app.seeds import import_tables_csv as cli
from app.tables_csv_import import build_preview, confirm_import, parse_tables_csv

SAMPLE_CSV = """name,seats,floor
T01,4,Main
T06,2,Terrace
"""

INVALID_CSV = """name,seats,floor
,4,Main
T02,0,Main
T03,4,Main
"""


class TestParseTablesCsv(unittest.TestCase):
    def test_happy_path(self):
        items = parse_tables_csv(SAMPLE_CSV)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].name, "T01")
        self.assertEqual(items[0].seats, 4)
        self.assertEqual(items[0].floor, "Main")

    def test_aliases(self):
        text = "mesa,capacidad,piso\nBarra,6,Terraza\n"
        items = parse_tables_csv(text)
        self.assertEqual(items[0].name, "Barra")
        self.assertEqual(items[0].seats, 6)
        self.assertEqual(items[0].floor, "Terraza")

    def test_missing_name(self):
        with self.assertRaises(ValueError) as ctx:
            parse_tables_csv("seats,floor\n4,Main\n")
        self.assertIn("missing_name_column", str(ctx.exception))

    def test_unknown_column(self):
        with self.assertRaises(ValueError) as ctx:
            parse_tables_csv("name,seats,sku\nT01,4,X\n")
        self.assertIn("unknown_csv_columns", str(ctx.exception))


class TestImportTablesCsvPipeline(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="Tables CSV Tenant")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id
        self.owner = models.User(
            email="tables-csv-owner@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant_id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        self.session.commit()

    def test_preview_and_confirm_creates_floors(self):
        items = parse_tables_csv(SAMPLE_CSV)
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.invalid, 0)
        self.assertEqual(preview.summary.create, 2)
        self.assertEqual(preview.summary.floors_to_create, 2)
        self.assertEqual(
            len(
                self.session.exec(
                    select(models.Table).where(models.Table.tenant_id == self.tenant_id)
                ).all()
            ),
            0,
        )

        result = confirm_import(self.session, self.tenant_id, preview.items)
        self.assertEqual(result.created, 2)
        self.assertEqual(result.floors_created, 2)

        floors = self.session.exec(
            select(models.Floor).where(models.Floor.tenant_id == self.tenant_id)
        ).all()
        self.assertEqual({f.name for f in floors}, {"Main", "Terrace"})

        # Idempotent update + no duplicate floors
        again = parse_tables_csv("name,seats,floor\nT01,6,Main\n")
        preview2 = build_preview(self.session, self.tenant_id, again)
        self.assertEqual(preview2.summary.update, 1)
        self.assertEqual(preview2.summary.floors_to_create, 0)
        result2 = confirm_import(self.session, self.tenant_id, preview2.items)
        self.assertEqual(result2.updated, 1)
        self.assertEqual(result2.floors_created, 0)
        table = self.session.exec(
            select(models.Table).where(
                models.Table.tenant_id == self.tenant_id, models.Table.name == "T01"
            )
        ).first()
        self.assertEqual(table.seat_count, 6)

    def test_preview_marks_invalid(self):
        items = parse_tables_csv(INVALID_CSV)
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.invalid, 2)
        self.assertEqual(preview.summary.valid, 1)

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
                        select(models.Table).where(models.Table.tenant_id == self.tenant_id)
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
                        select(models.Table).where(models.Table.tenant_id == self.tenant_id)
                    ).all()
                ),
                2,
            )
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
