"""Public signup rejects RFC 2606 / special-use email domains (#567)."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from pg_client_mixin import PgClientTestCase

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


class TestRegisterReservedEmailDomains(PgClientTestCase):
    def test_restaurant_register_rejects_example_com(self):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        r = self.client.post(
            "/register",
            params={
                "tenant_name": f"Reserved Dom Cafe {stamp}",
                "email": "owner@example.com",
                "password": "secretpass1",
                "full_name": "Owner",
                "address": "Street 1",
                "phone": "+491701234567",
            },
        )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "email_domain_not_allowed")

    def test_restaurant_register_accepts_real_domain(self):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        email = f"owner-ok-{stamp}@amvara.de"
        with (
            patch(
                "app.owner_signup.email_svc.send_owner_signup_verification_email",
                new_callable=AsyncMock,
                return_value=True,
            ),
            patch(
                "app.owner_signup.email_svc.smtp_credentials_configured",
                return_value=True,
            ),
        ):
            r = self.client.post(
                "/register",
                params={
                    "tenant_name": f"Ok Dom Cafe {stamp}",
                    "email": email,
                    "password": "secretpass1",
                    "full_name": "Owner",
                    "address": "Street 1",
                    "phone": "+491701234567",
                },
            )
        self.assertEqual(r.status_code, 201, r.text)

    def test_restaurant_register_allows_substring_example(self):
        """myexample.com is not a reserved domain (substring only)."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        email = f"owner-sub-{stamp}@myexample.com"
        with (
            patch(
                "app.owner_signup.email_svc.send_owner_signup_verification_email",
                new_callable=AsyncMock,
                return_value=True,
            ),
            patch(
                "app.owner_signup.email_svc.smtp_credentials_configured",
                return_value=True,
            ),
        ):
            r = self.client.post(
                "/register",
                params={
                    "tenant_name": f"Substr Cafe {stamp}",
                    "email": email,
                    "password": "secretpass1",
                    "full_name": "Owner",
                    "address": "Street 1",
                    "phone": "+491701234567",
                },
            )
        self.assertEqual(r.status_code, 201, r.text)

    def test_provider_register_rejects_example_org(self):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        r = self.client.post(
            "/register/provider",
            json={
                "provider_name": f"Reserved Provider {stamp}",
                "email": f"prov-{stamp}@example.org",
                "password": "secretpass1",
                "full_name": "Prov",
            },
        )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "email_domain_not_allowed")

    def test_customer_register_rejects_foo_test(self):
        r = self.client.post(
            "/customer/register",
            json={
                "email": "guest@foo.test",
                "password": "secretpass1",
                "full_name": "Guest",
            },
        )
        self.assertEqual(r.status_code, 400, r.text)
        detail = r.json().get("detail") or {}
        self.assertEqual(detail.get("code"), "email_domain_not_allowed")
