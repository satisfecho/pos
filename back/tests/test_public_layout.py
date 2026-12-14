"""Tenant public_layout_template + storefront nav (#595)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from pg_client_mixin import PgClientTestCase

from app import models, security
from app.public_layout import (
    LAYOUT_MENU_FIRST,
    LAYOUT_STOREFRONT,
    normalize_public_layout_template,
    public_layout_api_fields,
    root_path_for_tenant,
    tenant_public_layout_template,
)
from app.tenant_custom_domain import assign_custom_domain_pending


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestPublicLayoutHelpers(PgClientTestCase):
    def test_normalize(self) -> None:
        self.assertEqual(normalize_public_layout_template(None), LAYOUT_MENU_FIRST)
        self.assertEqual(normalize_public_layout_template("STOREFRONT"), LAYOUT_STOREFRONT)
        self.assertEqual(normalize_public_layout_template("weird"), LAYOUT_MENU_FIRST)
        self.assertEqual(tenant_public_layout_template(None), LAYOUT_MENU_FIRST)


class TestPublicLayoutSettingsApi(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tenant = models.Tenant(
            name="Layout Cafe",
            timezone="UTC",
            public_slug="layout-cafe-madrid",
        )
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        pwd = security.get_password_hash("x")
        self.admin = models.User(
            email="layout-admin@amvara.de",
            hashed_password=pwd,
            full_name="Admin",
            role=models.UserRole.admin,
            tenant_id=self.tenant.id,
        )
        self.session.add(self.admin)
        self.session.commit()
        self.session.refresh(self.admin)

    def test_settings_get_default_and_put_storefront(self) -> None:
        ah = _bearer_headers(self.admin)
        r = self.client.get("/tenant/settings", headers=ah)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("public_layout_template"), LAYOUT_MENU_FIRST)
        self.assertTrue(r.json().get("storefront_nav_about"))
        self.assertTrue(r.json().get("storefront_nav_book"))
        self.assertTrue(r.json().get("storefront_nav_waitlist"))

        bad = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={"public_layout_template": "cms"},
        )
        self.assertEqual(bad.status_code, 400, bad.text)

        ok = self.client.put(
            "/tenant/settings",
            headers=ah,
            json={
                "public_layout_template": LAYOUT_STOREFRONT,
                "storefront_nav_about": True,
                "storefront_nav_book": False,
                "storefront_nav_waitlist": True,
            },
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        body = ok.json()
        self.assertEqual(body.get("public_layout_template"), LAYOUT_STOREFRONT)
        self.assertTrue(body.get("storefront_nav_about"))
        self.assertFalse(body.get("storefront_nav_book"))
        self.assertTrue(body.get("storefront_nav_waitlist"))

        self.session.refresh(self.tenant)
        self.assertEqual(tenant_public_layout_template(self.tenant), LAYOUT_STOREFRONT)
        self.assertEqual(root_path_for_tenant(self.tenant), "/site/layout-cafe-madrid")

    def test_resolve_host_root_path_storefront_only_when_verified(self) -> None:
        assign_custom_domain_pending(self.tenant, "menu.layout-cafe.test")
        self.session.add(self.tenant)
        self.session.commit()

        pending = self.client.get("/public/resolve-host?host=menu.layout-cafe.test")
        self.assertEqual(pending.status_code, 404, pending.text)

        self.tenant.custom_domain_verified_at = datetime.now(timezone.utc)
        self.tenant.public_layout_template = LAYOUT_STOREFRONT
        self.session.add(self.tenant)
        self.session.commit()

        ok = self.client.get("/public/resolve-host?host=menu.layout-cafe.test")
        self.assertEqual(ok.status_code, 200, ok.text)
        body = ok.json()
        self.assertEqual(body["public_layout_template"], LAYOUT_STOREFRONT)
        self.assertEqual(body["root_path"], "/site/layout-cafe-madrid")
        self.assertEqual(body["public_menu_path"], "/public-menu/layout-cafe-madrid")
        self.assertTrue(body["storefront_nav_about"])

        pub = self.client.get("/public/tenants/layout-cafe-madrid")
        self.assertEqual(pub.status_code, 200, pub.text)
        fields = public_layout_api_fields(self.tenant)
        self.assertEqual(pub.json().get("public_layout_template"), fields["public_layout_template"])
