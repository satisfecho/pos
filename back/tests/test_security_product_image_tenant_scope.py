"""Product create isolation and product-image replace file scope (#686)."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest import mock
from uuid import uuid4

from PIL import Image
from pg_client_mixin import PgClientTestCase

from app import main as main_app
from app import models, security


def _bearer_headers(user: models.User) -> dict[str, str]:
    token = security.create_access_token(
        {
            "sub": user.email,
            "tenant_id": user.tenant_id,
            "provider_id": getattr(user, "provider_id", None),
            "token_version": user.token_version,
        }
    )
    return {"Authorization": f"Bearer {token}"}


def _jpeg_bytes(color: tuple[int, int, int] = (200, 40, 40)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (12, 12), color).save(buf, format="JPEG")
    return buf.getvalue()


class TestSecurityProductImageTenantScope(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._tmpdir = tempfile.mkdtemp()
        self._uploads = Path(self._tmpdir)
        self._patcher = mock.patch.object(main_app, "UPLOADS_DIR", self._uploads)
        self._patcher.start()

        self.tenant_a = models.Tenant(name="Product Image Scope A")
        self.tenant_b = models.Tenant(name="Product Image Scope B")
        self.session.add(self.tenant_a)
        self.session.add(self.tenant_b)
        self.session.commit()
        self.session.refresh(self.tenant_a)
        self.session.refresh(self.tenant_b)

        self.owner_a = models.User(
            email=f"prod-img-scope-a-{uuid4().hex[:8]}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner A",
            tenant_id=self.tenant_a.id,
            role=models.UserRole.owner,
        )
        self.owner_b = models.User(
            email=f"prod-img-scope-b-{uuid4().hex[:8]}@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner B",
            tenant_id=self.tenant_b.id,
            role=models.UserRole.owner,
        )
        self.session.add(self.owner_a)
        self.session.add(self.owner_b)
        self.session.commit()
        self.session.refresh(self.owner_a)
        self.session.refresh(self.owner_b)
        self.headers_a = _bearer_headers(self.owner_a)
        self.headers_b = _bearer_headers(self.owner_b)

        self.tax_a = models.Tax(
            tenant_id=self.tenant_a.id,
            name="IVA A",
            rate_percent=10,
            valid_from=date(2020, 1, 1),
        )
        self.tax_b = models.Tax(
            tenant_id=self.tenant_b.id,
            name="IVA B",
            rate_percent=21,
            valid_from=date(2020, 1, 1),
        )
        self.session.add(self.tax_a)
        self.session.add(self.tax_b)
        self.session.commit()
        self.session.refresh(self.tax_a)
        self.session.refresh(self.tax_b)

    def tearDown(self) -> None:
        self._patcher.stop()
        shutil.rmtree(self._tmpdir, ignore_errors=True)
        super().tearDown()

    def _create_product(self, headers: dict[str, str], tenant_id: int, **extra):
        body = {
            "tenant_id": tenant_id,
            "name": extra.pop("name", f"Scope dish {uuid4().hex[:6]}"),
            "price_cents": extra.pop("price_cents", 900),
        }
        body.update(extra)
        return self.client.post("/products", headers=headers, json=body)

    def _upload_image(self, product_id: int, headers: dict[str, str], color=(20, 120, 200)):
        return self.client.post(
            f"/products/{product_id}/image",
            headers=headers,
            files={"file": ("dish.jpg", _jpeg_bytes(color), "image/jpeg")},
        )

    def test_create_ignores_client_id_and_image_filename(self) -> None:
        planted_id = 9_000_001
        r = self._create_product(
            self.headers_a,
            self.tenant_a.id,
            id=planted_id,
            image_filename="should-not-stick.jpg",
        )
        self.assertEqual(r.status_code, 200, r.text)
        created = r.json()
        self.assertNotEqual(created["id"], planted_id)
        self.assertIsNone(created.get("image_filename"))
        self.assertEqual(created["tenant_id"], self.tenant_a.id)

        later = self._create_product(self.headers_a, self.tenant_a.id, name="Later dish")
        self.assertEqual(later.status_code, 200, later.text)
        self.assertNotEqual(later.json()["id"], created["id"])

    def test_create_rejects_foreign_or_missing_tax_id(self) -> None:
        foreign = self._create_product(
            self.headers_a, self.tenant_a.id, tax_id=self.tax_b.id
        )
        self.assertEqual(foreign.status_code, 400, foreign.text)
        self.assertEqual(foreign.json().get("detail"), "Invalid tax")

        missing = self._create_product(self.headers_a, self.tenant_a.id, tax_id=999999)
        self.assertEqual(missing.status_code, 400, missing.text)
        self.assertEqual(missing.json().get("detail"), "Invalid tax")

    def test_create_accepts_own_tax_and_empty_tax(self) -> None:
        own = self._create_product(self.headers_a, self.tenant_a.id, tax_id=self.tax_a.id)
        self.assertEqual(own.status_code, 200, own.text)
        self.assertEqual(own.json()["tax_id"], self.tax_a.id)

        empty = self._create_product(self.headers_a, self.tenant_a.id, tax_id=None)
        self.assertEqual(empty.status_code, 200, empty.text)
        self.assertIsNone(empty.json().get("tax_id"))

        zero = self._create_product(self.headers_a, self.tenant_a.id, tax_id=0)
        self.assertEqual(zero.status_code, 200, zero.text)
        self.assertIsNone(zero.json().get("tax_id"))

    def test_same_tenant_create_update_and_image_replace(self) -> None:
        created = self._create_product(self.headers_a, self.tenant_a.id, name="Own dish")
        self.assertEqual(created.status_code, 200, created.text)
        product_id = created.json()["id"]

        updated = self.client.put(
            f"/products/{product_id}",
            headers=self.headers_a,
            json={"name": "Own dish updated", "tax_id": self.tax_a.id},
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["name"], "Own dish updated")
        self.assertEqual(updated.json()["tax_id"], self.tax_a.id)

        first = self._upload_image(product_id, self.headers_a, color=(10, 10, 200))
        self.assertEqual(first.status_code, 200, first.text)
        first_name = first.json()["image_filename"]
        self.assertTrue(first_name)
        first_path = self._uploads / str(self.tenant_a.id) / "products" / first_name
        self.assertTrue(first_path.is_file())

        second = self._upload_image(product_id, self.headers_a, color=(10, 200, 10))
        self.assertEqual(second.status_code, 200, second.text)
        second_name = second.json()["image_filename"]
        self.assertNotEqual(second_name, first_name)
        self.assertFalse(first_path.is_file())
        self.assertTrue(
            (self._uploads / str(self.tenant_a.id) / "products" / second_name).is_file()
        )

        listed = self.client.get("/products", headers=self.headers_a)
        self.assertEqual(listed.status_code, 200, listed.text)
        names = {row["name"] for row in listed.json()}
        self.assertIn("Own dish updated", names)

        deleted = self.client.delete(f"/products/{product_id}", headers=self.headers_a)
        self.assertEqual(deleted.status_code, 200, deleted.text)

    def test_image_replace_keeps_other_tenant_public_file(self) -> None:
        other_logo_dir = self._uploads / str(self.tenant_b.id) / "logo"
        other_logo_dir.mkdir(parents=True)
        other_logo = other_logo_dir / "logo.png"
        other_logo.write_bytes(b"tenant-b-logo")

        other_product_dir = self._uploads / str(self.tenant_b.id) / "products"
        other_product_dir.mkdir(parents=True)
        other_product_image = other_product_dir / "keep-b.jpg"
        other_product_image.write_bytes(b"tenant-b-product")

        created = self._create_product(self.headers_a, self.tenant_a.id, name="A dish")
        self.assertEqual(created.status_code, 200, created.text)
        product_id = created.json()["id"]
        product = self.session.get(models.Product, product_id)
        self.assertIsNotNone(product)
        product.image_filename = f"../{self.tenant_b.id}/logo/logo.png"
        self.session.add(product)
        self.session.commit()

        replaced = self._upload_image(product_id, self.headers_a)
        self.assertEqual(replaced.status_code, 200, replaced.text)
        self.assertTrue(other_logo.is_file())
        self.assertTrue(other_product_image.is_file())

        product.image_filename = f"{self.tenant_b.id}/products/keep-b.jpg"
        self.session.add(product)
        self.session.commit()
        replaced_again = self._upload_image(product_id, self.headers_a, color=(80, 80, 80))
        self.assertEqual(replaced_again.status_code, 200, replaced_again.text)
        self.assertTrue(other_logo.is_file())
        self.assertTrue(other_product_image.is_file())

    def test_image_replace_keeps_shared_catalog_file(self) -> None:
        token = f"scope-{uuid4().hex[:12]}"
        catalog_dir = self._uploads / "providers" / token / "products"
        catalog_dir.mkdir(parents=True)
        catalog_file = catalog_dir / "shared.jpg"
        catalog_file.write_bytes(b"shared-catalog")

        created = self._create_product(self.headers_a, self.tenant_a.id, name="Catalog dish")
        self.assertEqual(created.status_code, 200, created.text)
        product_id = created.json()["id"]
        product = self.session.get(models.Product, product_id)
        self.assertIsNotNone(product)
        product.image_filename = f"providers/{token}/products/shared.jpg"
        self.session.add(product)
        self.session.commit()

        replaced = self._upload_image(product_id, self.headers_a)
        self.assertEqual(replaced.status_code, 200, replaced.text)
        self.assertTrue(catalog_file.is_file())
        new_name = replaced.json()["image_filename"]
        self.assertTrue(
            (self._uploads / str(self.tenant_a.id) / "products" / new_name).is_file()
        )
        self.assertFalse(str(new_name).startswith("providers/"))
