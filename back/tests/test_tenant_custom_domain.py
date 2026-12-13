"""Tests for tenant custom_domain (BYOD Host resolve + ownership proof, #570/#574)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from pg_client_mixin import PgClientTestCase

from app import models
from app.tenant_custom_domain import (
    CustomDomainError,
    WELL_KNOWN_PATH,
    assign_custom_domain_pending,
    clear_custom_domain,
    custom_domain_status,
    custom_domain_txt_name,
    is_platform_host,
    normalize_custom_domain,
    resolve_tenant_by_host,
    strip_host_port,
    verify_custom_domain_ownership,
    _txt_records_contain_token,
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

    def test_txt_token_match(self):
        tok = "abcTOKEN123"
        self.assertTrue(_txt_records_contain_token([f'"{tok}"'], tok))
        self.assertTrue(
            _txt_records_contain_token([f"satisfecho-domain-verification={tok}"], tok)
        )
        self.assertFalse(_txt_records_contain_token(['"other"'], tok))

    def test_txt_name_and_status_helpers(self):
        self.assertEqual(
            custom_domain_txt_name("menu.cafe.test"),
            "_satisfecho-domain.menu.cafe.test",
        )
        t = models.Tenant(name="X", email="pos-byod-status@amvara.de")
        self.assertEqual(custom_domain_status(t), "none")
        assign_custom_domain_pending(t, "menu.cafe.test")
        self.assertEqual(custom_domain_status(t), "pending")
        self.assertTrue((t.custom_domain_challenge or "").strip())
        t.custom_domain_verified_at = datetime.now(timezone.utc)
        self.assertEqual(custom_domain_status(t), "verified")
        clear_custom_domain(t)
        self.assertEqual(custom_domain_status(t), "none")
        self.assertIsNone(t.custom_domain_challenge)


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

    def _mark_verified(self, hostname: str) -> None:
        assign_custom_domain_pending(self.tenant, hostname)
        self.tenant.custom_domain_verified_at = datetime.now(timezone.utc)
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

    def test_resolve_ignores_unverified_pending(self):
        assign_custom_domain_pending(self.tenant, "menu.byod-cafe.test")
        self.session.add(self.tenant)
        self.session.commit()

        self.assertIsNone(resolve_tenant_by_host(self.session, "menu.byod-cafe.test"))

        self.tenant.custom_domain_verified_at = datetime.now(timezone.utc)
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

    def test_resolve_host_endpoint_requires_verified(self):
        assign_custom_domain_pending(self.tenant, "guest.byod-cafe.test")
        self.session.add(self.tenant)
        self.session.commit()

        pending = self.client.get(
            "/public/resolve-host",
            headers={"Host": "guest.byod-cafe.test"},
        )
        self.assertEqual(pending.status_code, 404, pending.text)

        self.tenant.custom_domain_verified_at = datetime.now(timezone.utc)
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

    def test_well_known_serves_challenge(self):
        assign_custom_domain_pending(self.tenant, "proof.byod-cafe.test")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)
        token = self.tenant.custom_domain_challenge
        self.assertTrue(token)

        resp = self.client.get(
            WELL_KNOWN_PATH,
            headers={"Host": "proof.byod-cafe.test"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.text.strip(), token)

        via_q = self.client.get(f"{WELL_KNOWN_PATH}?host=proof.byod-cafe.test")
        self.assertEqual(via_q.status_code, 200, via_q.text)
        self.assertEqual(via_q.text.strip(), token)

        missing = self.client.get(
            WELL_KNOWN_PATH,
            headers={"Host": "nobody.example.com"},
        )
        self.assertEqual(missing.status_code, 404)

    def test_verify_endpoint_marks_verified(self):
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
            email="pos-byod-verify@amvara.de",
            hashed_password=pwd,
            full_name="Byod Verify",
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
            json={"custom_domain": "verify.byod-cafe.test"},
        )
        self.assertEqual(put_ok.status_code, 200, put_ok.text)
        body = put_ok.json()
        self.assertEqual(body.get("custom_domain_status"), "pending")
        self.assertTrue(body.get("custom_domain_challenge"))
        self.assertEqual(
            body.get("custom_domain_txt_name"),
            "_satisfecho-domain.verify.byod-cafe.test",
        )

        fail = self.client.post("/tenant/settings/custom-domain/verify", headers=headers)
        self.assertEqual(fail.status_code, 400, fail.text)

        self.session.refresh(self.tenant)
        challenge = self.tenant.custom_domain_challenge
        assert challenge

        # Monkeypatch ownership checks via verify helper path: set verified by injecting
        # through a direct call then confirm API resolve works after DB update.
        ok, method = verify_custom_domain_ownership(
            self.tenant,
            check_dns=lambda _h, t: t == challenge,
            check_http=lambda _h, _t: False,
        )
        self.assertTrue(ok)
        self.assertEqual(method, "dns")
        self.session.add(self.tenant)
        self.session.commit()

        resolved = self.client.get("/public/resolve-host?host=verify.byod-cafe.test")
        self.assertEqual(resolved.status_code, 200, resolved.text)

        # API verify when already verified
        again = self.client.post("/tenant/settings/custom-domain/verify", headers=headers)
        self.assertEqual(again.status_code, 200, again.text)
        self.assertEqual(again.json().get("custom_domain_status"), "verified")

    def test_settings_custom_domain_unique_and_clear_releases(self):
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
        self.assertIsNone(self.tenant.custom_domain_verified_at)
        self.assertTrue((self.tenant.custom_domain_challenge or "").strip())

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
        self.assertIsNone(self.tenant.custom_domain_challenge)
        self.assertIsNone(self.tenant.custom_domain_verified_at)

        # After clear, other tenant can claim the hostname
        reclaim = self.client.put(
            "/tenant/settings",
            headers=_bearer(admin2),
            json={"custom_domain": "www.my-restaurant.com"},
        )
        self.assertEqual(reclaim.status_code, 200, reclaim.text)

    def test_soft_delete_housekeeping_releases_domain(self):
        import asyncio

        from app.inactive_tenant_housekeeping import run_inactive_tenant_housekeeping

        now = datetime.now(timezone.utc)
        assign_custom_domain_pending(self.tenant, "hold.byod-cafe.test")
        self.tenant.custom_domain_verified_at = now
        self.tenant.created_at = now - timedelta(days=40)
        self.tenant.inactivity_warning_sent_at = now - timedelta(days=10)
        self.session.add(self.tenant)
        owner = models.User(
            email="pos-byod-inactive@amvara.de",
            hashed_password="x",
            full_name="Inactive Owner",
            role=models.UserRole.owner,
            tenant_id=self.tenant.id,
            email_verified=True,
            last_login_at=now - timedelta(days=40),
        )
        self.session.add(owner)
        self.session.commit()
        self.session.refresh(self.tenant)
        self.assertEqual(self.tenant.custom_domain, "hold.byod-cafe.test")
        tid = self.tenant.id

        result = asyncio.run(
            run_inactive_tenant_housekeeping(
                self.session,
                dry_run=False,
                now=now,
                include_demo=True,
                send_emails=False,
                tenant_ids=[tid],
            )
        )
        self.session.refresh(self.tenant)
        self.assertIn(tid, result["soft_deleted"])
        self.assertIsNotNone(self.tenant.soft_deleted_at)
        self.assertIsNone(self.tenant.custom_domain)
        self.assertIsNone(self.tenant.custom_domain_challenge)
        self.assertIsNone(self.tenant.custom_domain_verified_at)


if __name__ == "__main__":
    unittest.main()
