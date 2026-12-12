"""Tests for tenant custom_domain (BYOD Host resolve, #570)."""

from __future__ import annotations

from datetime import datetime, timezone
import unittest

from pg_client_mixin import PgClientTestCase

from app import models
from app.tenant_custom_domain import (
    CustomDomainError,
    is_platform_host,
    normalize_custom_domain,
    resolve_tenant_by_host,
    strip_host_port,
)


class TenantCustomDomainUnitTests(unittest.TestCase):
    def test_strip_host_port(self):
        self.assertEqual(strip_host_port("Menu.Example.com:443"), "menu.example.com")
        self.assertEqual(strip_host_port("localhost:4202"), "localhost")

    def test_normalize_hostname_and_url(self):
        self.assertEqual(normalize_custom_domain("Menu.Example.COM"), "menu.example.com")
        self.assertEqual(
            normalize_custom_domain("https://menu.example.com/path"),
            "menu.example.com",
        )
        self.assertIsNone(normalize_custom_domain(""))
        self.assertIsNone(normalize_custom_domain("   "))

    def test_normalize_rejects_reserved_and_ip(self):
        with self.assertRaises(CustomDomainError) as ctx:
            normalize_custom_domain("satisfecho.de")
        self.assertEqual(ctx.exception.code, "reserved")
        with self.assertRaises(CustomDomainError):
            normalize_custom_domain("127.0.0.1")
        with self.assertRaises(CustomDomainError):
            normalize_custom_domain("not a host!!!")
        with self.assertRaises(CustomDomainError):
            normalize_custom_domain("intranet")  # not FQDN

    def test_is_platform_host(self):
        self.assertTrue(is_platform_host("satisfecho.de"))
        self.assertTrue(is_platform_host("localhost:4202"))
        self.assertTrue(is_platform_host("pos-dev.157.90.66.148.sslip.io"))
        self.assertFalse(is_platform_host("menu.gustazo.es"))


class TenantCustomDomainApiTests(PgClientTestCase):
    def setUp(self):
        super().setUp()
        tenant = models.Tenant(
            name="Byod Cafe",
            city="Madrid",
            email="pos-byod-test@amvara.de",
            public_slug="byod-cafe-madrid",
        )
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(tenant)
        self.tenant = tenant

    def test_resolve_by_host_and_soft_delete(self):
        self.tenant.custom_domain = "menu.byod-cafe.test"
        self.session.add(self.tenant)
        self.session.commit()

        found = resolve_tenant_by_host(self.session, "Menu.Byod-Cafe.Test:443")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.id, self.tenant.id)

        self.assertIsNone(resolve_tenant_by_host(self.session, "satisfecho.de"))
        self.assertIsNone(resolve_tenant_by_host(self.session, "unknown.example.com"))

        self.tenant.soft_deleted_at = datetime.now(timezone.utc)
        self.session.add(self.tenant)
        self.session.commit()
        self.assertIsNone(resolve_tenant_by_host(self.session, "menu.byod-cafe.test"))

    def test_resolve_host_endpoint(self):
        self.tenant.custom_domain = "guest.byod-cafe.test"
        self.session.add(self.tenant)
        self.session.commit()

        ok = self.client.get(
            "/public/resolve-host",
            headers={"Host": "guest.byod-cafe.test"},
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        body = ok.json()
        self.assertEqual(body["tenant_id"], self.tenant.id)
        self.assertEqual(body["custom_domain"], "guest.byod-cafe.test")
        self.assertEqual(body["public_menu_path"], "/public-menu/byod-cafe-madrid")

        via_query = self.client.get("/public/resolve-host?host=guest.byod-cafe.test")
        self.assertEqual(via_query.status_code, 200, via_query.text)

        platform = self.client.get(
            "/public/resolve-host",
            headers={"Host": "satisfecho.de"},
        )
        self.assertEqual(platform.status_code, 404)

        missing = self.client.get("/public/resolve-host?host=nobody.example.com")
        self.assertEqual(missing.status_code, 404)

    def test_settings_custom_domain_unique(self):
        from datetime import timedelta

        from app import security

        def _bearer(user: models.User) -> dict[str, str]:
            data = {
                "sub": user.email,
                "tenant_id": user.tenant_id,
                "provider_id": getattr(user, "provider_id", None),
                "token_version": user.token_version,
            }
            token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
            return {"Authorization": f"Bearer {token}"}

        pwd = security.get_password_hash("x")
        admin = models.User(
            email="pos-byod-owner@amvara.de",
            hashed_password=pwd,
            full_name="Byod Owner",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(admin)
        self.session.commit()
        self.session.refresh(admin)
        headers = _bearer(admin)

        put_ok = self.client.put(
            "/tenant/settings",
            headers=headers,
            json={"custom_domain": "https://WWW.My-Restaurant.COM/"},
        )
        self.assertEqual(put_ok.status_code, 200, put_ok.text)
        self.session.refresh(self.tenant)
        self.assertEqual(self.tenant.custom_domain, "www.my-restaurant.com")

        other = models.Tenant(name="Other", email="pos-byod-other@amvara.de")
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)
        admin2 = models.User(
            email="pos-byod-owner2@amvara.de",
            hashed_password=pwd,
            full_name="Other Owner",
            role=models.UserRole.admin,
            tenant_id=other.id,
        )
        self.session.add(admin2)
        self.session.commit()
        self.session.refresh(admin2)
        clash = self.client.put(
            "/tenant/settings",
            headers=_bearer(admin2),
            json={"custom_domain": "www.my-restaurant.com"},
        )
        self.assertEqual(clash.status_code, 400, clash.text)

        reserved = self.client.put(
            "/tenant/settings",
            headers=headers,
            json={"custom_domain": "satisfecho.de"},
        )
        self.assertEqual(reserved.status_code, 400, reserved.text)

        clear = self.client.put(
            "/tenant/settings",
            headers=headers,
            json={"custom_domain": ""},
        )
        self.assertEqual(clear.status_code, 200, clear.text)
        self.session.refresh(self.tenant)
        self.assertIsNone(self.tenant.custom_domain)


if __name__ == "__main__":
    unittest.main()
