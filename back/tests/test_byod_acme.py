"""Unit tests for BYOD ACME hostname gate (#594)."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.byod_acme import (
    ByodAcmeError,
    assert_hostname_issuable,
    cert_name_for_hostname,
    is_safe_acme_hostname,
    list_verified_hostnames,
    pem_basename_for_hostname,
)
from app import models


class ByodAcmeUnitTests(unittest.TestCase):
    def test_safe_hostname(self):
        self.assertTrue(is_safe_acme_hostname("menu.cafe.example"))
        self.assertFalse(is_safe_acme_hostname("../evil"))
        self.assertFalse(is_safe_acme_hostname("menu cafe.com"))
        self.assertFalse(is_safe_acme_hostname("localhost"))
        self.assertFalse(is_safe_acme_hostname(""))

    def test_pem_and_cert_name(self):
        self.assertEqual(pem_basename_for_hostname("Menu.Cafe.TEST"), "menu.cafe.test.pem")
        self.assertEqual(cert_name_for_hostname("menu.cafe.test"), "byod-menu.cafe.test")
        with self.assertRaises(ByodAcmeError):
            pem_basename_for_hostname("bad host")

    def test_assert_issuable_fail_closed(self):
        verified = ["menu.ok.test", "other.ok.test"]
        self.assertEqual(assert_hostname_issuable("Menu.Ok.TEST", verified), "menu.ok.test")
        with self.assertRaises(ByodAcmeError) as ctx:
            assert_hostname_issuable("pending.not-in-list.test", verified)
        self.assertEqual(ctx.exception.code, "not_verified")
        with self.assertRaises(ByodAcmeError):
            assert_hostname_issuable("satisfecho.de", verified)

    def test_list_verified_skips_pending_and_soft_deleted(self):
        session = MagicMock()
        verified = models.Tenant(
            id=1,
            name="A",
            email="byod-acme-a@amvara.de",
            custom_domain="menu.a.test",
            custom_domain_verified_at=datetime.now(timezone.utc),
        )
        pending = models.Tenant(
            id=2,
            name="B",
            email="byod-acme-b@amvara.de",
            custom_domain="menu.b.test",
            custom_domain_verified_at=None,
        )
        soft = models.Tenant(
            id=3,
            name="C",
            email="byod-acme-c@amvara.de",
            custom_domain="menu.c.test",
            custom_domain_verified_at=datetime.now(timezone.utc),
            soft_deleted_at=datetime.now(timezone.utc),
        )
        # list_verified queries only verified_at IS NOT NULL; simulate that filter
        session.exec.return_value.all.return_value = [verified, soft]
        hosts = list_verified_hostnames(session)
        self.assertEqual(hosts, ["menu.a.test"])
        self.assertNotIn("menu.b.test", hosts)
        self.assertNotIn("menu.c.test", hosts)


if __name__ == "__main__":
    unittest.main()
