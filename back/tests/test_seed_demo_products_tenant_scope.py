"""Regression: seed_demo_products must not pollute non-demo tenants (#621)."""

from __future__ import annotations

import unittest
from uuid import uuid4

from pg_client_mixin import PgClientTestCase
from sqlmodel import col, select

from app import models
from app.seeds.seed_demo_products import (
    DEMO_PRODUCT_NAMES,
    DEMO_TENANT_ID,
    cleanup_non_demo_seed_products,
    is_seed_like_demo_product,
    seed_demo_tenant,
)


class TestSeedLikeFingerprint(unittest.TestCase):
    def test_tecate_light_seed_fingerprint(self):
        self.assertTrue(
            is_seed_like_demo_product("Tecate Light", 400, "Beverages", None)
        )

    def test_rejects_different_price_or_image(self):
        self.assertFalse(
            is_seed_like_demo_product("Tecate Light", 500, "Beverages", None)
        )
        self.assertFalse(
            is_seed_like_demo_product("Tecate Light", 400, "Beverages", "x.jpg")
        )
        self.assertFalse(
            is_seed_like_demo_product("Tecate Light", 400, "Main Course", None)
        )

    def test_rejects_unknown_name(self):
        self.assertFalse(is_seed_like_demo_product("House Wine", 400, "Beverages", None))


class TestSeedDemoProductsTenantScope(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name=f"Non-demo seed scope {uuid4().hex[:8]}",
            email=f"pos-seed-scope-{uuid4().hex}@amvara.de",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.assertNotEqual(self.tenant.id, DEMO_TENANT_ID)

        self.session.add(
            models.Product(
                tenant_id=self.tenant.id,
                name="Anahita Special",
                price_cents=1800,
                category="Main Course",
            )
        )
        self.session.commit()

    def _demo_names_on_tenant(self, tenant_id: int) -> set[str]:
        rows = self.session.exec(
            select(models.Product.name).where(
                models.Product.tenant_id == tenant_id,
                col(models.Product.name).in_(DEMO_PRODUCT_NAMES),
            )
        ).all()
        return set(rows)

    def test_seed_demo_tenant_does_not_add_demo_names_to_other_tenants(self):
        before = self._demo_names_on_tenant(self.tenant.id)
        self.assertEqual(before, set())

        seed_demo_tenant(self.session)
        self.session.commit()

        after = self._demo_names_on_tenant(self.tenant.id)
        self.assertEqual(after, set())
        self.assertNotIn("Tecate Light", after)

    def test_cleanup_removes_seed_like_pollution_keeps_owner_variants(self):
        polluted = models.Product(
            tenant_id=self.tenant.id,
            name="Tecate Light",
            price_cents=400,
            category="Beverages",
            image_filename=None,
        )
        owner_variant = models.Product(
            tenant_id=self.tenant.id,
            name="Coca Cola",
            price_cents=350,  # different from seed 300
            category="Beverages",
            image_filename=None,
        )
        self.session.add(polluted)
        self.session.add(owner_variant)
        self.session.commit()
        self.session.refresh(polluted)
        self.session.refresh(owner_variant)

        stats = cleanup_non_demo_seed_products(self.session)
        self.session.commit()

        self.assertGreaterEqual(stats["deleted"], 1)
        self.assertGreaterEqual(stats["ambiguous_left"], 1)

        names = self._demo_names_on_tenant(self.tenant.id)
        self.assertNotIn("Tecate Light", names)
        self.assertIn("Coca Cola", names)

        still = self.session.get(models.Product, owner_variant.id)
        self.assertIsNotNone(still)
        self.assertEqual(still.price_cents, 350)
