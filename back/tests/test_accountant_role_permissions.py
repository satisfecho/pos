"""Accountant role: report:read only; no order/settings writes (#474)."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from app import models, security
from app.main import app
from app.permissions import Permission, ROLE_PERMISSIONS, has_permission
from pg_client_mixin import PgClientTestCase


class TestAccountantRolePermissions:
    def test_accountant_has_report_read_only(self) -> None:
        perms = ROLE_PERMISSIONS[models.UserRole.accountant]
        assert perms == {Permission.REPORT_READ}

    def test_accountant_denied_write_permissions(self) -> None:
        user = models.User(
            email="accountant@test.local",
            hashed_password="x",
            role=models.UserRole.accountant,
            tenant_id=1,
        )
        denied = [
            Permission.ORDER_MARK_PAID,
            Permission.ORDER_DELETE,
            Permission.ORDER_UPDATE_STATUS,
            Permission.ORDER_READ,
            Permission.SETTINGS_UPDATE,
            Permission.SETTINGS_READ,
            Permission.PRODUCT_WRITE,
            Permission.PRODUCT_READ,
            Permission.USER_CREATE,
            Permission.USER_READ,
            Permission.INVENTORY_WRITE,
            Permission.TABLE_WRITE,
        ]
        for perm in denied:
            assert not has_permission(user, perm), perm.value
        assert has_permission(user, Permission.REPORT_READ)


class TestAccountantReportsApi(PgClientTestCase):
    def test_accountant_can_read_reports_not_write_products(self) -> None:
        tenant = models.Tenant(name="Accountant reports API")
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)

        user = models.User(
            email="accountant-api-474@test.local",
            hashed_password=security.get_password_hash("secret"),
            tenant_id=tenant.id,
            role=models.UserRole.accountant,
        )
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)

        token = security.create_access_token(
            {"sub": user.email, "tenant_id": tenant.id, "role": user.role.value},
            expires_delta=timedelta(minutes=30),
        )
        headers = {"Authorization": f"Bearer {token}"}
        client = TestClient(app)
        to_d = date.today()
        from_d = to_d - timedelta(days=7)
        sales = client.get(
            f"/reports/sales?from_date={from_d.isoformat()}&to_date={to_d.isoformat()}",
            headers=headers,
        )
        self.assertEqual(sales.status_code, 200, sales.text)

        products = client.post(
            "/products",
            headers=headers,
            json={"name": "blocked", "price": 100},
        )
        self.assertIn(products.status_code, (401, 403, 404, 422))
