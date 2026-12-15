"""Tests for POST /products/bulk-price-adjust preview + confirm."""

from __future__ import annotations

import unittest
from datetime import timedelta

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.product_bulk_price import adjust_price_cents


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestAdjustRoundingUnit(unittest.TestCase):
    def test_ending_95_avoids_501(self) -> None:
        # 500 * 1.002 = 501 → nearest .95 is 495
        self.assertEqual(adjust_price_cents(500, 0.2, "ending_95"), 495)
        # 455 * 1.10 = 500.5 → nearest .95 is 495
        self.assertEqual(adjust_price_cents(455, 10, "ending_95"), 495)
        # 500 * 1.10 = 550 → nearest .95 is 595
        self.assertEqual(adjust_price_cents(500, 10, "ending_95"), 595)

    def test_ending_99_and_none(self) -> None:
        self.assertEqual(adjust_price_cents(1000, 10, "ending_99"), 1099)
        self.assertEqual(adjust_price_cents(1000, 10, "none"), 1100)
        self.assertEqual(adjust_price_cents(1000, 10, "ending_00"), 1100)
        self.assertEqual(adjust_price_cents(1030, 0, "step_50"), 1050)

    def test_step_10_nearest_ten_cents(self) -> None:
        # 265 * 1.02 = 270.3 → 2.70
        self.assertEqual(adjust_price_cents(265, 2, "step_10"), 270)
        # 305 * 1.02 ≈ 311.1 → 3.10
        self.assertEqual(adjust_price_cents(305, 2, "step_10"), 310)
        # 2095 * 1.01 = 2115.95 → 21.20
        self.assertEqual(adjust_price_cents(2095, 1, "step_10"), 2120)
        # 2105 * 1.0 = 2105 → 21.10 (already on a ten-cent boundary after half-up to step)
        self.assertEqual(adjust_price_cents(2104, 0, "step_10"), 2100)
        self.assertEqual(adjust_price_cents(2105, 0, "step_10"), 2110)


class TestProductBulkPriceApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(name="Bulk Price Tenant")
        self.other = models.Tenant(name="Other Tenant")
        self.session.add(self.tenant)
        self.session.add(self.other)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.session.refresh(self.other)

        self.owner = models.User(
            email="bulk-price-owner@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Owner",
            tenant_id=self.tenant.id,
            role=models.UserRole.owner,
        )
        self.kitchen = models.User(
            email="bulk-price-kitchen@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Kitchen",
            tenant_id=self.tenant.id,
            role=models.UserRole.kitchen,
        )
        self.session.add(self.owner)
        self.session.add(self.kitchen)
        self.session.commit()
        self.session.refresh(self.owner)
        self.session.refresh(self.kitchen)
        self.headers = _bearer_headers(self.owner)
        self.headers_kitchen = _bearer_headers(self.kitchen)

        self.p1 = models.Product(tenant_id=self.tenant.id, name="Soup", price_cents=500)
        self.p2 = models.Product(tenant_id=self.tenant.id, name="Steak", price_cents=2000)
        self.p_other = models.Product(tenant_id=self.other.id, name="Other", price_cents=900)
        self.session.add(self.p1)
        self.session.add(self.p2)
        self.session.add(self.p_other)
        self.session.commit()
        self.session.refresh(self.p1)
        self.session.refresh(self.p2)

    def test_preview_and_confirm_percent_ending_95(self) -> None:
        body = {"percent": 10, "rounding": "ending_95"}
        preview = self.client.post(
            "/products/bulk-price-adjust/preview",
            headers=self.headers,
            json=body,
        )
        self.assertEqual(preview.status_code, 200, preview.text)
        data = preview.json()
        self.assertEqual(data["summary"]["changed"], 2)
        by_name = {row["name"]: row for row in data["items"]}
        self.assertEqual(by_name["Soup"]["new_price_cents"], 595)
        self.assertEqual(by_name["Steak"]["new_price_cents"], 2195)

        confirm = self.client.post(
            "/products/bulk-price-adjust/confirm",
            headers=self.headers,
            json=body,
        )
        self.assertEqual(confirm.status_code, 200, confirm.text)
        self.assertEqual(confirm.json()["updated"], 2)

        listed = self.client.get("/products", headers=self.headers)
        prices = {row["name"]: row["price_cents"] for row in listed.json()}
        self.assertEqual(prices["Soup"], 595)
        self.assertEqual(prices["Steak"], 2195)

        # Other tenant untouched
        other_owner = models.User(
            email="bulk-price-other@test.local",
            hashed_password=security.get_password_hash("secret"),
            full_name="Other Owner",
            tenant_id=self.other.id,
            role=models.UserRole.owner,
        )
        self.session.add(other_owner)
        self.session.commit()
        self.session.refresh(other_owner)
        other_list = self.client.get("/products", headers=_bearer_headers(other_owner))
        self.assertEqual(other_list.json()[0]["price_cents"], 900)

    def test_product_ids_filter(self) -> None:
        body = {"percent": 10, "rounding": "none", "product_ids": [self.p1.id]}
        confirm = self.client.post(
            "/products/bulk-price-adjust/confirm",
            headers=self.headers,
            json=body,
        )
        self.assertEqual(confirm.status_code, 200, confirm.text)
        self.assertEqual(confirm.json()["updated"], 1)
        listed = self.client.get("/products", headers=self.headers)
        prices = {row["name"]: row["price_cents"] for row in listed.json()}
        self.assertEqual(prices["Soup"], 550)
        self.assertEqual(prices["Steak"], 2000)

    def test_requires_product_write(self) -> None:
        r = self.client.post(
            "/products/bulk-price-adjust/preview",
            headers=self.headers_kitchen,
            json={"percent": 5, "rounding": "none"},
        )
        self.assertEqual(r.status_code, 403, r.text)

    def test_percent_out_of_range(self) -> None:
        r = self.client.post(
            "/products/bulk-price-adjust/preview",
            headers=self.headers,
            json={"percent": -100, "rounding": "none"},
        )
        self.assertEqual(r.status_code, 400, r.text)
