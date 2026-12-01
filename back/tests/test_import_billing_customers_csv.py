"""Tests for billing customers CSV migration import (#467)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

from app import models, security
from app.billing_customers_csv_import import (
    build_preview,
    confirm_import,
    parse_billing_customers_csv,
)
from app.seeds import import_billing_customers_csv as cli

SAMPLE_CSV = """name,company_name,tax_id,email,phone
Ana Lopez,Lopez SL,B12345678,ana.lopez@amvara.de,+34600111222
Ralf Roeber,Amvara GmbH,DE123456789,ralf.roeber@amvara.de,+491701234567
"""

INVALID_CSV = """name,tax_id,email
,B1,x@amvara.de
No Keys,,
Ok Person,B999,ok@amvara.de
"""


class TestParseBillingCustomersCsv(unittest.TestCase):
    def test_happy_path(self):
        items = parse_billing_customers_csv(SAMPLE_CSV)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].email, "ana.lopez@amvara.de")
        self.assertEqual(items[1].tax_id, "DE123456789")

    def test_aliases(self):
        text = "nombre,cif,correo\nCliente,B1,c@amvara.de\n"
        items = parse_billing_customers_csv(text)
        self.assertEqual(items[0].name, "Cliente")
        self.assertEqual(items[0].tax_id, "B1")
        self.assertEqual(items[0].email, "c@amvara.de")


class TestImportBillingCustomersCsvPipeline(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        tenant = models.Tenant(name="Customers CSV Tenant")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant_id = tenant.id
        self.owner = models.User(
            email="customers-csv-owner@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant_id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        self.session.commit()

    def test_email_then_tax_id_default_and_idempotent(self):
        items = parse_billing_customers_csv(SAMPLE_CSV)
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.match_mode, "email_then_tax_id")
        self.assertEqual(preview.summary.invalid, 0)
        self.assertEqual(preview.summary.create, 2)
        result = confirm_import(self.session, self.tenant_id, preview.items)
        self.assertEqual(result.created, 2)

        update_csv = (
            "name,company_name,tax_id,email\n"
            "Ana Updated,Lopez SL,B12345678,ana.lopez@amvara.de\n"
        )
        again = parse_billing_customers_csv(update_csv)
        preview2 = build_preview(self.session, self.tenant_id, again)
        self.assertEqual(preview2.summary.update, 1)
        self.assertEqual(preview2.items[0].match_key, "email")
        result2 = confirm_import(self.session, self.tenant_id, preview2.items)
        self.assertEqual(result2.updated, 1)
        customer = self.session.exec(
            select(models.BillingCustomer).where(
                models.BillingCustomer.tenant_id == self.tenant_id,
                models.BillingCustomer.email == "ana.lopez@amvara.de",
            )
        ).first()
        self.assertEqual(customer.name, "Ana Updated")

    def test_tax_id_then_email_mode(self):
        tenant = self.session.get(models.Tenant, self.tenant_id)
        tenant.billing_customer_import_match = "tax_id_then_email"
        self.session.add(tenant)
        self.session.commit()

        existing = models.BillingCustomer(
            tenant_id=self.tenant_id,
            name="Old",
            tax_id="B12345678",
            email="other@amvara.de",
        )
        self.session.add(existing)
        self.session.commit()

        items = parse_billing_customers_csv(
            "name,tax_id,email\nNew Name,B12345678,ana.lopez@amvara.de\n"
        )
        preview = build_preview(self.session, self.tenant_id, items)
        self.assertEqual(preview.summary.match_mode, "tax_id_then_email")
        self.assertEqual(preview.summary.update, 1)
        self.assertEqual(preview.items[0].match_key, "tax_id")

    def test_preview_invalid_without_keys(self):
        items = parse_billing_customers_csv(INVALID_CSV)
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
            code2 = cli.run(
                tenant_id=self.tenant_id, csv_path=path, apply=True, session=self.session
            )
            self.assertEqual(code2, 0)
            self.assertEqual(
                len(
                    self.session.exec(
                        select(models.BillingCustomer).where(
                            models.BillingCustomer.tenant_id == self.tenant_id
                        )
                    ).all()
                ),
                2,
            )
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
