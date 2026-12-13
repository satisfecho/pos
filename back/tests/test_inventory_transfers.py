"""Warehouse transfers + pick lists (GitHub #588)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.inventory_models import (
    InventoryCategory,
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    Supplier,
    UnitOfMeasure,
    Warehouse,
    WarehouseStock,
)
from app.inventory_service import get_or_create_default_warehouse
from app.security import get_password_hash
from sqlmodel import select


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestInventoryTransfers(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Transfer Tenant")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.owner = models.User(
            email="tr-owner@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Transfer Owner",
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner)
        self.session.commit()
        self.session.refresh(self.owner)

        self.item = InventoryItem(
            tenant_id=self.tenant.id,
            sku="TR-SKU-1",
            name="Olive oil",
            unit=UnitOfMeasure.liter,
            category=InventoryCategory.ingredients,
            current_quantity=Decimal("10"),
            average_cost_cents=500,
        )
        self.session.add(self.item)
        self.session.commit()
        self.session.refresh(self.item)

        self.main = get_or_create_default_warehouse(self.session, self.tenant.id)
        self.cold = Warehouse(
            tenant_id=self.tenant.id,
            name="Cold room",
            code="COLD",
            is_default=False,
            is_active=True,
        )
        self.session.add(self.cold)
        self.session.flush()
        self.session.add(
            WarehouseStock(
                tenant_id=self.tenant.id,
                warehouse_id=self.main.id,
                inventory_item_id=self.item.id,
                quantity=Decimal("10"),
            )
        )
        self.session.commit()
        self.session.refresh(self.cold)

        self.headers = _bearer_headers(self.owner)

    def test_transfer_draft_ship_receive_moves_warehouse_stock(self) -> None:
        create = self.client.post(
            "/inventory/transfers",
            json={
                "from_warehouse_id": self.main.id,
                "to_warehouse_id": self.cold.id,
                "notes": "Restock bar",
                "items": [
                    {
                        "inventory_item_id": self.item.id,
                        "quantity": 3,
                        "unit": "liter",
                    }
                ],
            },
            headers=self.headers,
        )
        self.assertEqual(create.status_code, 200, create.text)
        body = create.json()
        self.assertEqual(body["status"], "draft")
        self.assertTrue(body["transfer_number"].startswith("TR-"))
        transfer_id = body["id"]

        ship = self.client.post(
            f"/inventory/transfers/{transfer_id}/ship",
            headers=self.headers,
        )
        self.assertEqual(ship.status_code, 200, ship.text)
        self.assertEqual(ship.json()["status"], "shipped")

        main_qty = self.session.exec(
            select(WarehouseStock)
            .where(WarehouseStock.warehouse_id == self.main.id)
            .where(WarehouseStock.inventory_item_id == self.item.id)
        ).first()
        cold_qty = self.session.exec(
            select(WarehouseStock)
            .where(WarehouseStock.warehouse_id == self.cold.id)
            .where(WarehouseStock.inventory_item_id == self.item.id)
        ).first()
        self.assertEqual(Decimal(str(main_qty.quantity)), Decimal("7"))
        self.assertTrue(cold_qty is None or Decimal(str(cold_qty.quantity)) == Decimal("0"))

        self.session.refresh(self.item)
        self.assertEqual(Decimal(str(self.item.current_quantity)), Decimal("10"))

        receive = self.client.post(
            f"/inventory/transfers/{transfer_id}/receive",
            headers=self.headers,
        )
        self.assertEqual(receive.status_code, 200, receive.text)
        self.assertEqual(receive.json()["status"], "received")

        self.session.expire_all()
        cold_qty = self.session.exec(
            select(WarehouseStock)
            .where(WarehouseStock.warehouse_id == self.cold.id)
            .where(WarehouseStock.inventory_item_id == self.item.id)
        ).first()
        self.assertIsNotNone(cold_qty)
        self.assertEqual(Decimal(str(cold_qty.quantity)), Decimal("3"))

        self.session.refresh(self.item)
        self.assertEqual(Decimal(str(self.item.current_quantity)), Decimal("10"))

    def test_ship_blocks_negative_stock_by_default(self) -> None:
        create = self.client.post(
            "/inventory/transfers",
            json={
                "from_warehouse_id": self.main.id,
                "to_warehouse_id": self.cold.id,
                "items": [
                    {
                        "inventory_item_id": self.item.id,
                        "quantity": 99,
                        "unit": "liter",
                    }
                ],
            },
            headers=self.headers,
        )
        self.assertEqual(create.status_code, 200, create.text)
        transfer_id = create.json()["id"]

        ship = self.client.post(
            f"/inventory/transfers/{transfer_id}/ship",
            headers=self.headers,
        )
        self.assertEqual(ship.status_code, 400)
        self.assertIn("Insufficient stock", ship.json()["detail"])

    def test_ship_allows_negative_when_tenant_setting_on(self) -> None:
        self.tenant.inventory_allow_negative_stock = True
        self.session.add(self.tenant)
        self.session.commit()

        create = self.client.post(
            "/inventory/transfers",
            json={
                "from_warehouse_id": self.main.id,
                "to_warehouse_id": self.cold.id,
                "items": [
                    {
                        "inventory_item_id": self.item.id,
                        "quantity": 12,
                        "unit": "liter",
                    }
                ],
            },
            headers=self.headers,
        )
        self.assertEqual(create.status_code, 200, create.text)
        transfer_id = create.json()["id"]

        ship = self.client.post(
            f"/inventory/transfers/{transfer_id}/ship",
            headers=self.headers,
        )
        self.assertEqual(ship.status_code, 200, ship.text)
        self.assertEqual(ship.json()["status"], "shipped")

        self.session.expire_all()
        main_qty = self.session.exec(
            select(WarehouseStock)
            .where(WarehouseStock.warehouse_id == self.main.id)
            .where(WarehouseStock.inventory_item_id == self.item.id)
        ).first()
        self.assertEqual(Decimal(str(main_qty.quantity)), Decimal("-2"))

    def test_transfer_pick_list_and_po_pick_list(self) -> None:
        create = self.client.post(
            "/inventory/transfers",
            json={
                "from_warehouse_id": self.main.id,
                "to_warehouse_id": self.cold.id,
                "items": [
                    {
                        "inventory_item_id": self.item.id,
                        "quantity": 2,
                        "unit": "liter",
                    }
                ],
            },
            headers=self.headers,
        )
        self.assertEqual(create.status_code, 200, create.text)
        transfer_id = create.json()["id"]
        line_id = create.json()["items"][0]["id"]

        pick = self.client.get(
            f"/inventory/transfers/{transfer_id}/pick-list",
            headers=self.headers,
        )
        self.assertEqual(pick.status_code, 200, pick.text)
        pick_body = pick.json()
        self.assertEqual(pick_body["kind"], "transfer")
        self.assertEqual(len(pick_body["lines"]), 1)
        self.assertEqual(pick_body["lines"][0]["quantity"], 2.0)

        update = self.client.put(
            f"/inventory/transfers/{transfer_id}/pick-list",
            json={"items": [{"transfer_item_id": line_id, "quantity_picked": 2}]},
            headers=self.headers,
        )
        self.assertEqual(update.status_code, 200, update.text)
        self.assertEqual(update.json()["lines"][0]["quantity_picked"], 2.0)

        supplier = Supplier(tenant_id=self.tenant.id, name="Oil Co")
        self.session.add(supplier)
        self.session.flush()
        po = PurchaseOrder(
            tenant_id=self.tenant.id,
            order_number="PO-TEST-0001",
            supplier_id=supplier.id,
            status=PurchaseOrderStatus.approved,
            created_by_id=self.owner.id,
        )
        self.session.add(po)
        self.session.flush()
        self.session.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                inventory_item_id=self.item.id,
                quantity_ordered=Decimal("5"),
                quantity_received=Decimal("1"),
                unit=UnitOfMeasure.liter,
                unit_cost_cents=400,
                line_total_cents=2000,
            )
        )
        self.session.commit()
        self.session.refresh(po)

        po_pick = self.client.get(
            f"/inventory/purchase-orders/{po.id}/pick-list",
            headers=self.headers,
        )
        self.assertEqual(po_pick.status_code, 200, po_pick.text)
        po_body = po_pick.json()
        self.assertEqual(po_body["kind"], "purchase_order_receive")
        self.assertEqual(len(po_body["lines"]), 1)
        self.assertEqual(po_body["lines"][0]["quantity"], 4.0)

    def test_cross_tenant_transfer_rejected(self) -> None:
        other = models.Tenant(name="Other Tenant")
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)
        other_wh = Warehouse(
            tenant_id=other.id,
            name="Other Main",
            code="OM",
            is_default=True,
            is_active=True,
        )
        self.session.add(other_wh)
        self.session.commit()
        self.session.refresh(other_wh)

        resp = self.client.post(
            "/inventory/transfers",
            json={
                "from_warehouse_id": self.main.id,
                "to_warehouse_id": other_wh.id,
                "items": [
                    {
                        "inventory_item_id": self.item.id,
                        "quantity": 1,
                        "unit": "liter",
                    }
                ],
            },
            headers=self.headers,
        )
        self.assertEqual(resp.status_code, 400)
