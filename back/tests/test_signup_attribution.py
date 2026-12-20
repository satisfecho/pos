"""Signup attribution classifier + register persistence."""

from __future__ import annotations

import sys
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.signup_attribution import (  # noqa: E402
    attribution_dict_from_params,
    classify_source_category,
    normalize_landing_path,
    normalize_referrer_host,
)
from app import models, security  # noqa: E402


class TestSignupAttributionClassifier(unittest.TestCase):
    def test_direct_when_empty(self) -> None:
        self.assertEqual(
            classify_source_category(referrer_host=None, utm_source=None),
            "direct",
        )

    def test_search_google(self) -> None:
        self.assertEqual(
            classify_source_category(referrer_host="www.google.com", utm_source=None),
            "search",
        )

    def test_social_x(self) -> None:
        self.assertEqual(
            classify_source_category(referrer_host="x.com", utm_source=None),
            "social",
        )

    def test_other_website(self) -> None:
        self.assertEqual(
            classify_source_category(referrer_host="news.ycombinator.com", utm_source=None),
            "other",
        )

    def test_normalize_host_from_url(self) -> None:
        self.assertEqual(
            normalize_referrer_host("https://LinkedIn.com/feed"),
            "linkedin.com",
        )


class TestNormalizeLandingPath(unittest.TestCase):
    def test_drops_query_and_fragment(self) -> None:
        self.assertEqual(
            normalize_landing_path("/reset-password?token=placeholder#frag"),
            "/reset-password",
        )
        self.assertEqual(
            normalize_landing_path("/features/reservations?utm_source=newsletter"),
            "/features/reservations",
        )

    def test_strips_query_from_absolute_url(self) -> None:
        self.assertEqual(
            normalize_landing_path("https://satisfecho.de/customer/verify-email?token=placeholder"),
            "/customer/verify-email",
        )

    def test_redacts_capability_path_segments(self) -> None:
        self.assertEqual(normalize_landing_path("/menu/placeholder-table"), "/menu")
        self.assertEqual(
            normalize_landing_path("/menu/placeholder-table/payment-success"),
            "/menu/payment-success",
        )
        self.assertEqual(normalize_landing_path("/display/placeholder-table"), "/display")
        self.assertEqual(normalize_landing_path("/loyalty/card/placeholder-member"), "/loyalty/card")
        self.assertEqual(normalize_landing_path("/book/1"), "/book/1")


class TestSignupAttributionRegister(PgClientTestCase):
    @patch("app.owner_signup.issue_and_send_owner_code", return_value=False)
    def test_register_persists_attribution(self, _send) -> None:
        email = "attr-signup@amvara.de"
        r = self.client.post(
            "/register",
            params={
                "tenant_name": "Attr Cafe",
                "email": email,
                "password": "secretpass1",
                "full_name": "Attr Owner",
                "referrer_host": "www.google.com",
                "utm_source": "newsletter",
                "utm_medium": "email",
                "utm_campaign": "spring",
                "landing_path": "/features/reservations?utm_source=newsletter",
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        tenant_id = r.json()["tenant_id"]
        from app import models

        tenant = self.session.get(models.Tenant, tenant_id)
        self.assertIsNotNone(tenant)
        assert tenant is not None
        self.assertEqual(tenant.signup_referrer_host, "www.google.com")
        self.assertEqual(tenant.signup_utm_source, "newsletter")
        self.assertEqual(tenant.signup_utm_medium, "email")
        self.assertEqual(tenant.signup_utm_campaign, "spring")
        self.assertEqual(tenant.signup_landing_path, "/features/reservations")
        self.assertEqual(tenant.signup_source_category, "search")

    @patch("app.owner_signup.issue_and_send_owner_code", return_value=False)
    def test_register_strips_query_from_landing_path(self, _send) -> None:
        r = self.client.post(
            "/register",
            params={
                "tenant_name": "Attr Query Cafe",
                "email": "attr-query-signup@amvara.de",
                "password": "secretpass1",
                "full_name": "Attr Owner",
                "landing_path": "/reset-password?token=placeholder",
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        tenant = self.session.get(models.Tenant, r.json()["tenant_id"])
        self.assertIsNotNone(tenant)
        assert tenant is not None
        self.assertEqual(tenant.signup_landing_path, "/reset-password")
        self.assertNotIn("placeholder", tenant.signup_landing_path or "")

    def test_register_visit_records_row(self) -> None:
        r = self.client.post(
            "/public/register-visit",
            json={
                "referrer_host": "linkedin.com",
                "utm_source": "linkedin",
                "landing_path": "/register",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["source_category"], "social")

    def test_register_visit_stores_safe_landing_path(self) -> None:
        r = self.client.post(
            "/public/register-visit",
            json={
                "referrer_host": "linkedin.com",
                "landing_path": "/reservation?token=placeholder",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        row = self.session.get(models.RegisterPageVisit, r.json()["id"])
        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row.landing_path, "/reservation")
        self.assertNotIn("placeholder", row.landing_path or "")

    def test_attribution_dict_helpers(self) -> None:
        attrs = attribution_dict_from_params(
            referrer="https://duckduckgo.com/?q=pos",
            utm_source=None,
            landing_path="/pricing",
        )
        self.assertEqual(attrs["signup_referrer_host"], "duckduckgo.com")
        self.assertEqual(attrs["signup_source_category"], "search")
        self.assertEqual(attrs["signup_landing_path"], "/pricing")

    def test_platform_tenant_detail_sanitizes_stored_landing_path(self) -> None:
        operator = models.User(
            email="platform-attr-ops@amvara.de",
            hashed_password=security.get_password_hash("secret"),
            full_name="Ops",
            role=models.UserRole.platform_operator,
            tenant_id=None,
            provider_id=None,
            email_verified=True,
        )
        tenant = models.Tenant(
            name="Stored Attr Cafe",
            signup_landing_path="/menu/placeholder-table?token=placeholder",
        )
        self.session.add(operator)
        self.session.add(tenant)
        self.session.commit()
        self.session.refresh(operator)
        self.session.refresh(tenant)

        token = security.create_access_token(
            {
                "sub": operator.email,
                "tenant_id": None,
                "provider_id": None,
                "token_version": operator.token_version,
                "is_platform_operator": True,
            },
            expires_delta=timedelta(minutes=30),
        )
        r = self.client.get(
            f"/platform/tenants/{tenant.id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        landing = r.json().get("signup_landing_path")
        self.assertEqual(landing, "/menu")
        self.assertNotIn("placeholder", landing or "")
