"""Tenant isolation for table floor_id and floor default waiter (#677)."""
from __future__ import annotations

from datetime import timedelta

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

from app import models, security
from app.order_payment_service import floor_surcharge_percent_for_order
from app.security import get_password_hash
from app.table_helpers import resolve_table_effective_waiter
from app.tables_csv_import import TableImportPreviewRow, confirm_import


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestSecurityTableFloorTenantScope(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.t_a = models.Tenant(name="Table Floor Scope A")
        self.t_b = models.Tenant(name="Table Floor Scope B")
        self.session.add(self.t_a)
        self.session.add(self.t_b)
        self.session.commit()
        self.session.refresh(self.t_a)
        self.session.refresh(self.t_b)

        self.owner_a = models.User(
            email="table-floor-scope-a@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Owner A",
            tenant_id=self.t_a.id,
            role=models.UserRole.owner,
        )
        self.owner_b = models.User(
            email="table-floor-scope-b@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Owner B",
            tenant_id=self.t_b.id,
            role=models.UserRole.owner,
        )
        self.waiter_a = models.User(
            email="table-floor-waiter-a@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Waiter Alpha",
            tenant_id=self.t_a.id,
            role=models.UserRole.waiter,
        )
        self.waiter_b = models.User(
            email="secret-waiter-b@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Secret Other Tenant Waiter",
            tenant_id=self.t_b.id,
            role=models.UserRole.waiter,
        )
        self.session.add(self.owner_a)
        self.session.add(self.owner_b)
        self.session.add(self.waiter_a)
        self.session.add(self.waiter_b)
        self.session.commit()
        self.session.refresh(self.owner_a)
        self.session.refresh(self.owner_b)
        self.session.refresh(self.waiter_a)
        self.session.refresh(self.waiter_b)

        self.floor_a = models.Floor(
            tenant_id=self.t_a.id,
            name="Main A",
            sort_order=1,
            default_waiter_id=self.waiter_a.id,
            surcharge_percent=10,
        )
        self.floor_b = models.Floor(
            tenant_id=self.t_b.id,
            name="Hidden Floor B",
            sort_order=1,
            default_waiter_id=self.waiter_b.id,
            surcharge_percent=40,
        )
        self.session.add(self.floor_a)
        self.session.add(self.floor_b)
        self.session.commit()
        self.session.refresh(self.floor_a)
        self.session.refresh(self.floor_b)

        self.table_a = models.Table(
            tenant_id=self.t_a.id,
            name="T-A1",
            floor_id=self.floor_a.id,
            seat_count=4,
        )
        self.session.add(self.table_a)
        self.session.commit()
        self.session.refresh(self.table_a)

        self.headers_a = _bearer_headers(self.owner_a)

    def test_create_and_update_reject_foreign_or_missing_floor(self) -> None:
        missing = self.client.post(
            "/tables",
            json={"name": "T-missing", "floor_id": 9_999_999},
            headers=self.headers_a,
        )
        self.assertEqual(missing.status_code, 404, missing.text)
        self.assertIn("Floor not found", missing.text)

        foreign = self.client.post(
            "/tables",
            json={"name": "T-foreign", "floor_id": self.floor_b.id},
            headers=self.headers_a,
        )
        self.assertEqual(foreign.status_code, 404, foreign.text)
        self.assertIn("Floor not found", foreign.text)

        created = self.client.post(
            "/tables",
            json={"name": "T-ok", "floor_id": self.floor_a.id},
            headers=self.headers_a,
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json().get("floor_id"), self.floor_a.id)

        updated = self.client.put(
            f"/tables/{self.table_a.id}",
            json={"floor_id": self.floor_b.id},
            headers=self.headers_a,
        )
        self.assertEqual(updated.status_code, 404, updated.text)
        self.session.expire_all()
        table = self.session.get(models.Table, self.table_a.id)
        self.assertIsNotNone(table)
        self.assertEqual(table.floor_id, self.floor_a.id)

        same = self.client.put(
            f"/tables/{self.table_a.id}",
            json={"floor_id": self.floor_a.id, "seat_count": 6},
            headers=self.headers_a,
        )
        self.assertEqual(same.status_code, 200, same.text)
        self.assertEqual(same.json().get("seat_count"), 6)

    def test_csv_confirm_rejects_foreign_floor_id(self) -> None:
        row = TableImportPreviewRow(
            row_index=0,
            name="T-csv-foreign",
            seat_count=4,
            floor_name="Hidden Floor B",
            floor_id=self.floor_b.id,
            floor_will_create=False,
            valid=True,
            errors=[],
            action="create",
            existing_table_id=None,
        )
        result = confirm_import(self.session, self.t_a.id, [row])
        self.assertEqual(result.created, 0)
        self.assertEqual(result.skipped, 1)
        tables = self.session.exec(
            select(models.Table).where(models.Table.tenant_id == self.t_a.id)
        ).all()
        self.assertFalse(any(t.floor_id == self.floor_b.id for t in tables))
        self.assertFalse(any(t.name == "T-csv-foreign" for t in tables))

        http = self.client.post(
            "/tables/bulk-import/confirm",
            json={
                "items": [
                    {
                        "row_index": 0,
                        "name": "T-csv-http",
                        "seat_count": 2,
                        "floor_name": "Hidden Floor B",
                        "floor_id": self.floor_b.id,
                        "floor_will_create": False,
                        "valid": True,
                        "errors": [],
                        "action": "create",
                    }
                ]
            },
            headers=self.headers_a,
        )
        self.assertEqual(http.status_code, 404, http.text)
        self.assertIn("Floor not found", http.text)

        ok_row = TableImportPreviewRow(
            row_index=0,
            name="T-csv-ok",
            seat_count=4,
            floor_name="Main A",
            floor_id=self.floor_a.id,
            floor_will_create=False,
            valid=True,
            errors=[],
            action="create",
        )
        ok = confirm_import(self.session, self.t_a.id, [ok_row])
        self.assertEqual(ok.created, 1)

    def test_table_reads_do_not_leak_foreign_floor_waiter(self) -> None:
        planted = models.Table(
            tenant_id=self.t_a.id,
            name="T-planted",
            floor_id=self.floor_b.id,
            seat_count=2,
        )
        self.session.add(planted)
        self.session.commit()
        self.session.refresh(planted)

        listed = self.client.get("/tables", headers=self.headers_a)
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertNotIn("Secret Other Tenant Waiter", listed.text)
        self.assertNotIn("secret-waiter-b@test.local", listed.text)
        row = next(r for r in listed.json() if r["id"] == planted.id)
        self.assertIsNone(row.get("effective_waiter_id"))
        self.assertIsNone(row.get("effective_waiter_name"))

        statused = self.client.get("/tables/with-status", headers=self.headers_a)
        self.assertEqual(statused.status_code, 200, statused.text)
        self.assertNotIn("Secret Other Tenant Waiter", statused.text)
        self.assertNotIn("secret-waiter-b@test.local", statused.text)
        srow = next(r for r in statused.json() if r["id"] == planted.id)
        self.assertIsNone(srow.get("effective_waiter_id"))
        self.assertIsNone(srow.get("effective_waiter_name"))

        waiter_id, waiter_name = resolve_table_effective_waiter(self.session, planted)
        self.assertIsNone(waiter_id)
        self.assertIsNone(waiter_name)

        same = self.client.get("/tables", headers=self.headers_a)
        same_row = next(r for r in same.json() if r["id"] == self.table_a.id)
        self.assertEqual(same_row.get("effective_waiter_id"), self.waiter_a.id)
        self.assertEqual(same_row.get("effective_waiter_name"), "Waiter Alpha")

    def test_foreign_floor_does_not_apply_surcharge(self) -> None:
        planted = models.Table(
            tenant_id=self.t_a.id,
            name="T-surcharge",
            floor_id=self.floor_b.id,
            seat_count=2,
        )
        self.session.add(planted)
        self.session.commit()
        self.session.refresh(planted)
        order = models.Order(
            tenant_id=self.t_a.id,
            table_id=planted.id,
            status=models.OrderStatus.pending,
            order_channel=models.OrderChannel.table,
        )
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        self.assertEqual(floor_surcharge_percent_for_order(self.session, order), 0)

        good = models.Order(
            tenant_id=self.t_a.id,
            table_id=self.table_a.id,
            status=models.OrderStatus.pending,
            order_channel=models.OrderChannel.table,
        )
        self.session.add(good)
        self.session.commit()
        self.session.refresh(good)
        self.assertEqual(floor_surcharge_percent_for_order(self.session, good), 10)
