"""Signup attribution classifier + register persistence."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from pg_client_mixin import PgClientTestCase

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.signup_attribution import (  # noqa: E402
    attribution_dict_from_params,
    classify_source_category,
    normalize_referrer_host,
)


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
        self.assertTrue((tenant.signup_landing_path or "").startswith("/features/reservations"))
        self.assertEqual(tenant.signup_source_category, "search")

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

    def test_attribution_dict_helpers(self) -> None:
        attrs = attribution_dict_from_params(
            referrer="https://duckduckgo.com/?q=pos",
            utm_source=None,
            landing_path="/pricing",
        )
        self.assertEqual(attrs["signup_referrer_host"], "duckduckgo.com")
        self.assertEqual(attrs["signup_source_category"], "search")
        self.assertEqual(attrs["signup_landing_path"], "/pricing")
