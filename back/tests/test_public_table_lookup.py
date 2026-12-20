"""Public table lookup: token confirmation vs printed-name hints (GitHub #38 / #653)."""

import json
import unittest

from pg_client_mixin import PgClientTestCase
from sqlmodel import select

from app import models


def _json_has_token(payload, token: str) -> bool:
    return token in json.dumps(payload)


class TestPublicTableLookup(PgClientTestCase):
    def setUp(self):
        super().setUp()
        self.tenant = models.Tenant(name="Lookup Tenant A")
        self.session.add(self.tenant)
        self.session.commit()
        self.session.refresh(self.tenant)

        self.floor = models.Floor(name="Main", tenant_id=self.tenant.id)
        self.session.add(self.floor)
        self.session.commit()
        self.session.refresh(self.floor)

        # Avoid colliding with seeded demo tables named T01–T10 on shared dev DBs.
        self.table = models.Table(
            name="LU-SINGLE-38",
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            is_active=True,
        )
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

    def test_lookup_by_token(self):
        r = self.client.get("/public/table-lookup", params={"q": self.table.token})
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertEqual(b["table_token"], self.table.token)
        self.assertFalse(b["ambiguous"])
        self.assertFalse(b.get("qr_required"))
        self.assertEqual(b["choices"], [])

    def test_lookup_by_printed_name_hides_token(self):
        r = self.client.get("/public/table-lookup", params={"q": "lu-single-38"})
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertIsNone(b["table_token"])
        self.assertFalse(b["ambiguous"])
        self.assertTrue(b["qr_required"])
        self.assertEqual(b["tenant_id"], self.tenant.id)
        self.assertEqual(b["tenant_name"], "Lookup Tenant A")
        self.assertEqual(b["table_name"], "LU-SINGLE-38")
        self.assertEqual(b["choices"], [])
        self.assertFalse(_json_has_token(b, self.table.token))

    def test_lookup_unknown_returns_404(self):
        r = self.client.get("/public/table-lookup", params={"q": "NO_SUCH_TABLE_XYZ"})
        self.assertEqual(r.status_code, 404, r.text)

    def test_lookup_ambiguous_same_name_two_tenants_hides_tokens(self):
        t2 = models.Tenant(name="Lookup Tenant B")
        self.session.add(t2)
        self.session.commit()
        self.session.refresh(t2)
        f2 = models.Floor(name="Main", tenant_id=t2.id)
        self.session.add(f2)
        self.session.commit()
        self.session.refresh(f2)
        tab2 = models.Table(
            name="LU-AMB-38",
            tenant_id=t2.id,
            floor_id=f2.id,
            is_active=True,
        )
        self.session.add(tab2)
        self.session.commit()
        self.session.refresh(tab2)

        self.table.name = "LU-AMB-38"
        self.session.add(self.table)
        self.session.commit()
        self.session.refresh(self.table)

        r = self.client.get("/public/table-lookup", params={"q": "lu-amb-38"})
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertIsNone(b["table_token"])
        self.assertTrue(b["ambiguous"])
        self.assertTrue(b["qr_required"])
        self.assertEqual(len(b["choices"]), 2)
        for choice in b["choices"]:
            self.assertNotIn("table_token", choice)
        tenant_names = {c["tenant_name"] for c in b["choices"]}
        self.assertEqual(tenant_names, {"Lookup Tenant A", "Lookup Tenant B"})
        self.assertFalse(_json_has_token(b, self.table.token))
        self.assertFalse(_json_has_token(b, tab2.token))

    def test_menu_opens_with_known_table_token(self):
        r = self.client.get(f"/menu/{self.table.token}")
        self.assertEqual(r.status_code, 200, r.text)

    def test_printed_name_lookup_scopes_to_verified_custom_domain_host(self):
        from datetime import datetime, timezone

        t2 = models.Tenant(
            name="Lookup Host Tenant",
            custom_domain="lookup-host.cafe.test",
            custom_domain_verified_at=datetime.now(timezone.utc),
        )
        self.session.add(t2)
        self.session.commit()
        self.session.refresh(t2)
        f2 = models.Floor(name="Main", tenant_id=t2.id)
        self.session.add(f2)
        self.session.commit()
        self.session.refresh(f2)
        tab2 = models.Table(
            name="LU-SINGLE-38",
            tenant_id=t2.id,
            floor_id=f2.id,
            is_active=True,
        )
        self.session.add(tab2)
        self.session.commit()
        self.session.refresh(tab2)

        r = self.client.get(
            "/public/table-lookup",
            params={"q": "LU-SINGLE-38"},
            headers={"Host": "lookup-host.cafe.test"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertIsNone(b["table_token"])
        self.assertFalse(b["ambiguous"])
        self.assertTrue(b["qr_required"])
        self.assertEqual(b["tenant_id"], t2.id)
        self.assertEqual(b["tenant_name"], "Lookup Host Tenant")
        self.assertFalse(_json_has_token(b, self.table.token))
        self.assertFalse(_json_has_token(b, tab2.token))

    def test_demo_table_returns_tenant_1_take_away_token(self):
        tenant1 = self.session.get(models.Tenant, 1)
        if tenant1 is None:
            tenant1 = models.Tenant(id=1, name="Demo Restaurant")
            self.session.add(tenant1)
            self.session.commit()
            self.session.refresh(tenant1)
        floor = models.Floor(name="Demo Main Lookup", tenant_id=1)
        self.session.add(floor)
        self.session.commit()
        self.session.refresh(floor)
        take_away = models.Table(
            name="Take Away",
            tenant_id=1,
            floor_id=floor.id,
            is_active=True,
        )
        self.session.add(take_away)
        self.session.commit()
        self.session.refresh(take_away)

        other = models.Table(
            name="Take Away",
            tenant_id=self.tenant.id,
            floor_id=self.floor.id,
            is_active=True,
        )
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)

        r = self.client.get("/public/demo-table")
        self.assertEqual(r.status_code, 200, r.text)
        token = r.json()["table_token"]
        self.assertTrue(token)
        self.assertNotEqual(token, other.token)
        returned = self.session.exec(
            select(models.Table).where(models.Table.token == token)
        ).first()
        self.assertIsNotNone(returned)
        self.assertEqual(returned.tenant_id, 1)
        self.assertEqual((returned.name or "").strip().casefold(), "take away")
        self.assertTrue(returned.is_active)
        menu = self.client.get(f"/menu/{token}")
        self.assertEqual(menu.status_code, 200, menu.text)

        name_lookup = self.client.get("/public/table-lookup", params={"q": "Take Away"})
        self.assertEqual(name_lookup.status_code, 200, name_lookup.text)
        self.assertIsNone(name_lookup.json()["table_token"])
        self.assertFalse(_json_has_token(name_lookup.json(), token))
        self.assertFalse(_json_has_token(name_lookup.json(), other.token))


if __name__ == "__main__":
    unittest.main()
