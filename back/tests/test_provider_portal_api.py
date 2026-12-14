"""Provider portal /provider/* routes (extracted to provider_portal_routes.py, #625)."""
from __future__ import annotations

import unittest
from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.security import get_password_hash


def _provider_bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": user.provider_id,
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestProviderPortalApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.provider = models.Provider(
            name="Portal Test Supplier",
            full_company_name="Portal Co SL",
            email="portal-co@test.local",
        )
        self.session.add(self.provider)
        self.session.commit()
        self.session.refresh(self.provider)

        self.provider_user = models.User(
            email="portal-provider@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Portal Provider",
            tenant_id=None,
            provider_id=self.provider.id,
            role=models.UserRole.provider,
        )
        self.tenant = models.Tenant(name="Portal Staff Tenant")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.staff = models.User(
            email="portal-staff@test.local",
            hashed_password=get_password_hash("secret"),
            full_name="Staff",
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.provider_user)
        self.session.add(self.staff)
        self.session.commit()
        self.session.refresh(self.provider_user)
        self.session.refresh(self.staff)

        self.catalog = models.ProductCatalog(
            name="Portal Catalog Wine",
            normalized_name="portal catalog wine",
            category="Wine",
            subcategory="Red",
        )
        self.session.add(self.catalog)
        self.session.commit()
        self.session.refresh(self.catalog)

    def test_provider_me_get_and_put(self) -> None:
        h = _provider_bearer_headers(self.provider_user)
        r = self.client.get("/provider/me", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(data["id"], self.provider.id)
        self.assertEqual(data["name"], "Portal Test Supplier")
        self.assertEqual(data["full_company_name"], "Portal Co SL")

        r2 = self.client.put(
            "/provider/me",
            json={"phone": "+34 600 000 001", "bank_name": "Test Bank"},
            headers=h,
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        body = r2.json()
        self.assertEqual(body["phone"], "+34 600 000 001")
        self.assertEqual(body["bank_name"], "Test Bank")
        self.session.refresh(self.provider)
        self.assertEqual(self.provider.phone, "+34 600 000 001")

    def test_staff_forbidden_on_provider_me(self) -> None:
        data = {
            "sub": self.staff.email,
            "tenant_id": self.staff.tenant_id,
            "provider_id": None,
            "token_version": self.staff.token_version,
        }
        token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
        r = self.client.get(
            "/provider/me", headers={"Authorization": f"Bearer {token}"}
        )
        self.assertEqual(r.status_code, 403, r.text)

    def test_catalog_and_product_crud(self) -> None:
        h = _provider_bearer_headers(self.provider_user)
        r_cat = self.client.get("/provider/catalog", headers=h)
        self.assertEqual(r_cat.status_code, 200, r_cat.text)
        names = {row["name"] for row in r_cat.json()}
        self.assertIn("Portal Catalog Wine", names)

        r_create = self.client.post(
            "/provider/products",
            json={
                "catalog_id": self.catalog.id,
                "name": "Portal Bottle",
                "price_cents": 1299,
                "availability": True,
            },
            headers=h,
        )
        self.assertEqual(r_create.status_code, 200, r_create.text)
        product_id = r_create.json()["id"]

        r_list = self.client.get("/provider/products", headers=h)
        self.assertEqual(r_list.status_code, 200, r_list.text)
        listed = [p for p in r_list.json() if p["id"] == product_id]
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["name"], "Portal Bottle")
        self.assertEqual(listed[0]["catalog_name"], "Portal Catalog Wine")

        r_put = self.client.put(
            f"/provider/products/{product_id}",
            json={"price_cents": 1499},
            headers=h,
        )
        self.assertEqual(r_put.status_code, 200, r_put.text)
        self.assertEqual(r_put.json()["price_cents"], 1499)

        r_del = self.client.delete(f"/provider/products/{product_id}", headers=h)
        self.assertEqual(r_del.status_code, 200, r_del.text)
        self.assertEqual(r_del.json()["status"], "deleted")

        r_list2 = self.client.get("/provider/products", headers=h)
        self.assertEqual(r_list2.status_code, 200, r_list2.text)
        self.assertFalse(any(p["id"] == product_id for p in r_list2.json()))


if __name__ == "__main__":
    unittest.main()
