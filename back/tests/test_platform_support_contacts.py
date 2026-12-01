"""Platform support WhatsApp contact list helpers / validation."""

from unittest import TestCase

from app.phone_utils import normalize_phone_to_e164
from app.platform_routes import _MAX_SUPPORT_CONTACTS


class PlatformSupportContactsTests(TestCase):
    def test_max_contacts_cap(self):
        self.assertEqual(_MAX_SUPPORT_CONTACTS, 10)

    def test_normalize_two_named_numbers(self):
        yoel = normalize_phone_to_e164("+34 612 345 678", "ES")
        ralf = normalize_phone_to_e164("+49 170 1234567", "DE")
        self.assertEqual(yoel, "+34612345678")
        self.assertEqual(ralf, "+491701234567")
