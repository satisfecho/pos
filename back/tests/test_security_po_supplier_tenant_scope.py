"""Tenant isolation for purchase-order / inventory supplier references (#508)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.inventory_models import (
    InventoryCategory,
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderStatus,
    Supplier,
    UnitOfMeasure,
)
from app.security import get_password_hash


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestSecurityPoSupplierTenantScope(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.t_a = models.Tenant(name="PO Scope Tenant A")
        self.t_b = models.Tenant(name="PO Scope Tenant B")
        self.session.add(self.t_a)
        self.session.add(self.t_b)
        self.session.commit()
        self.session.refresh(self.t_a)
        self.session.refresh(self.t_b)

        self.owner_a = models.User(
            email="po-scope-a@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Owner A",
            tenant_id=self.t_a.id,
            role=models.UserRole.owner,
        )
        self.owner_b = models.User(
            email="po-scope-b@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Owner B",
            tenant_id=self.t_b.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner_a)
        self.session.add(self.owner_b)
        self.session.commit()
        self.session.refresh(self.owner_a)
        self.session.refresh(self.owner_b)

        self.supplier_a = Supplier(
            tenant_id=self.t_a.id,
            name="Tenant A Supplier",
            code="A-SUP",
            contact_name="Alice",
            email="alice-supplier@test.local",
            phone="+34111111111",
        )
        self.supplier_b = Supplier(
            tenant_id=self.t_b.id,
            name="Secret Other Tenant Supplier",
            code="B-SECRET",
            contact_name="Bob Secret",
            email="bob-secret@test.local",
            phone="+34999999999",
            address="Hidden Street 1",
        )
        self.session.add(self.supplier_a)
        self.session.add(self.supplier_b)
        self.session.commit()
        self.session.refresh(self.supplier_a)
        self.session.refresh(self.supplier_b)

        self.item_a = InventoryItem(
            tenant_id=self.t_a.id,
            sku="PO-SCOPE-SKU-1",
            name="Flour",
            unit=UnitOfMeasure.kilogram,
            category=InventoryCategory.ingredients,
            current_quantity=Decimal("0"),
        )
        self.session.add(self.item_a)
        self.session.commit()
        self.session.refresh(self.item_a)

        self.headers_a = _bearer_headers(self.owner_a)

    def test_update_po_rejects_foreign_supplier_id(self) -> None:
        create = self.client.post(
            "/inventory/purchase-orders",
            json={
                "supplier_id": self.supplier_a.id,
                "notes": "draft",
                "items": [
                    {
                        "inventory_item_id": self.item_a.id,
                        "quantity_ordered": 1,
                        "unit": "kilogram",
                        "unit_cost_cents": 100,
                    }
                ],
            },
            headers=self.headers_a,
        )
        self.assertEqual(create.status_code, 200, create.text)
        po_id = create.json()["id"]

        update = self.client.put(
            f"/inventory/purchase-orders/{po_id}",
            json={"supplier_id": self.supplier_b.id},
            headers=self.headers_a,
        )
        self.assertEqual(update.status_code, 404, update.text)
        self.assertIn("Supplier not found", update.text)

        self.session.expire_all()
        po = self.session.get(PurchaseOrder, po_id)
        self.assertIsNotNone(po)
        self.assertEqual(po.supplier_id, self.supplier_a.id)

    def test_update_item_rejects_foreign_default_supplier_id(self) -> None:
        resp = self.client.put(
            f"/inventory/items/{self.item_a.id}",
            json={"default_supplier_id": self.supplier_b.id},
            headers=self.headers_a,
        )
        self.assertEqual(resp.status_code, 404, resp.text)
        self.assertIn("Supplier not found", resp.text)

        self.session.expire_all()
        item = self.session.get(InventoryItem, self.item_a.id)
        self.assertIsNotNone(item)
        self.assertIsNone(item.default_supplier_id)

    def test_po_reads_do_not_leak_foreign_supplier_details(self) -> None:
        """Even with a planted cross-tenant supplier_id, reads must not expose B's fields."""
        po = PurchaseOrder(
            tenant_id=self.t_a.id,
            order_number="PO-SCOPE-LEAK-0001",
            supplier_id=self.supplier_b.id,
            status=PurchaseOrderStatus.draft,
            created_by_id=self.owner_a.id,
            notes="planted bad ref",
        )
        self.session.add(po)
        self.session.commit()
        self.session.refresh(po)

        detail = self.client.get(
            f"/inventory/purchase-orders/{po.id}",
            headers=self.headers_a,
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        body = detail.json()
        self.assertIsNone(body.get("supplier"))
        text = detail.text
        self.assertNotIn("Secret Other Tenant Supplier", text)
        self.assertNotIn("bob-secret@test.local", text)
        self.assertNotIn("Bob Secret", text)
        self.assertNotIn("Hidden Street 1", text)

        listed = self.client.get("/inventory/purchase-orders", headers=self.headers_a)
        self.assertEqual(listed.status_code, 200, listed.text)
        row = next(r for r in listed.json() if r["id"] == po.id)
        self.assertIsNone(row.get("supplier_name"))
        self.assertNotIn("Secret Other Tenant Supplier", listed.text)
        self.assertNotIn("bob-secret@test.local", listed.text)

        pdf = self.client.get(
            f"/inventory/purchase-orders/{po.id}/pdf",
            headers=self.headers_a,
        )
        self.assertEqual(pdf.status_code, 200, pdf.text)
        pdf_bytes = pdf.content
        self.assertNotIn(b"Secret Other Tenant Supplier", pdf_bytes)
        self.assertNotIn(b"bob-secret@test.local", pdf_bytes)
        self.assertNotIn(b"Bob Secret", pdf_bytes)
        self.assertNotIn(b"Hidden Street 1", pdf_bytes)


if __name__ == "__main__":
    import unittest

    unittest.main()
