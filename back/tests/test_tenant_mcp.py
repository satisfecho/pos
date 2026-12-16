"""Tenant MCP keys, scopes, isolation, and tool smoke (#494 / #495)."""

from __future__ import annotations

import unittest
from datetime import timedelta
from unittest import mock

from pg_client_mixin import PgClientTestCase

from app import models, security
from app import mcp_service as mcp_svc
from app import mcp_tools
from app.settings import settings


def _assert_no_tenant_id_key(obj, path: str = "$") -> None:
    """Bearer MCP payloads must not expose a tenant_id field (#495)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "tenant_id":
                raise AssertionError(f"tenant_id leaked at {path}.{k}")
            _assert_no_tenant_id_key(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _assert_no_tenant_id_key(item, f"{path}[{i}]")


def _bearer_headers(user: models.User) -> dict[str, str]:
    data = {
        "sub": user.email,
        "tenant_id": user.tenant_id,
        "provider_id": getattr(user, "provider_id", None),
        "token_version": user.token_version,
    }
    token = security.create_access_token(data, expires_delta=timedelta(minutes=30))
    return {"Authorization": f"Bearer {token}"}


class TestTenantMcp(PgClientTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.t_a = models.Tenant(name="MCP Tenant A", mcp_enabled=True)
        self.t_b = models.Tenant(name="MCP Tenant B", mcp_enabled=True)
        self.session.add(self.t_a)
        self.session.add(self.t_b)
        self.session.commit()
        self.session.refresh(self.t_a)
        self.session.refresh(self.t_b)

        self.owner_a = models.User(
            email="mcp-owner-a@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner A",
            tenant_id=self.t_a.id,
            role=models.UserRole.owner,
        )
        self.owner_b = models.User(
            email="mcp-owner-b@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Owner B",
            tenant_id=self.t_b.id,
            role=models.UserRole.owner,
        )
        self.waiter_a = models.User(
            email="mcp-waiter-a@amvara.de",
            hashed_password=security.get_password_hash("x"),
            full_name="Waiter A",
            tenant_id=self.t_a.id,
            role=models.UserRole.waiter,
        )
        self.session.add(self.owner_a)
        self.session.add(self.owner_b)
        self.session.add(self.waiter_a)
        self.session.commit()
        self.session.refresh(self.owner_a)
        self.session.refresh(self.owner_b)
        self.session.refresh(self.waiter_a)

        product = models.Product(
            name="MCP Burger",
            price_cents=1500,
            tenant_id=self.t_a.id,
            category="Main Course",
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)
        self.product_id = product.id

    def _create_key(self, *, scope: str = "mcp:read", headers: dict | None = None) -> dict:
        h = headers or _bearer_headers(self.owner_a)
        r = self.client.post(
            "/tenant/mcp/keys",
            headers=h,
            json={"name": f"key-{scope}", "scope": scope},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertIn("token", body)
        self.assertTrue(body["token"].startswith("smcp_"))
        self.assertNotIn(body["token"], str(body.get("token_prefix")))
        return body

    def test_hash_auth_and_tool_smoke(self) -> None:
        created = self._create_key(scope="mcp:read")
        raw = created["token"]
        # Raw secret is not stored; hash lookup works
        key = mcp_svc.get_key_by_token(self.session, raw)
        self.assertEqual(key.id, created["id"])
        self.assertEqual(key.token_hash, mcp_svc.hash_mcp_token(raw))

        init = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "0"},
                },
            },
        )
        self.assertEqual(init.status_code, 200, init.text)
        self.assertEqual(init.json()["result"]["serverInfo"]["name"], "satisfecho-tenant-mcp")

        tools = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        self.assertEqual(tools.status_code, 200, tools.text)
        names = {t["name"] for t in tools.json()["result"]["tools"]}
        self.assertIn("get_daily_totals", names)
        self.assertIn("get_open_tables", names)
        self.assertNotIn("update_product", names)

        call = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_daily_totals", "arguments": {}},
            },
        )
        self.assertEqual(call.status_code, 200, call.text)
        result = call.json()["result"]
        self.assertFalse(result.get("isError"))
        self.assertIn("structuredContent", result)

        probe = self.client.get("/mcp", headers={"Authorization": f"Bearer {raw}"})
        self.assertEqual(probe.status_code, 200)
        probe_body = probe.json()
        _assert_no_tenant_id_key(probe_body)
        self.assertEqual(probe_body.get("tenant_name"), self.t_a.name)
        self.assertEqual(probe_body.get("transport"), "streamable-http")
        _assert_no_tenant_id_key(call.json())

    def test_write_menu_scope_includes_read_tools(self) -> None:
        names = {t["name"] for t in mcp_tools.tools_for_scope("mcp:write_menu")}
        self.assertIn("update_product", names)
        self.assertIn("list_products", names)
        self.assertIn("get_daily_totals", names)
        self.assertIn("get_open_tables", names)

        created = self._create_key(scope="mcp:write_menu")
        raw = created["token"]
        tools = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        self.assertEqual(tools.status_code, 200, tools.text)
        listed = {t["name"] for t in tools.json()["result"]["tools"]}
        self.assertIn("get_daily_totals", listed)
        self.assertIn("update_product", listed)
        _assert_no_tenant_id_key(tools.json())

        call = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "get_open_tables", "arguments": {}},
            },
        )
        self.assertEqual(call.status_code, 200, call.text)
        self.assertFalse(call.json()["result"].get("isError"))
        _assert_no_tenant_id_key(call.json())

    def test_scope_deny_write_on_read_key(self) -> None:
        created = self._create_key(scope="mcp:read")
        raw = created["token"]
        call = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "update_product",
                    "arguments": {"product_id": self.product_id, "price_cents": 1},
                },
            },
        )
        self.assertEqual(call.status_code, 200, call.text)
        self.assertTrue(call.json()["result"].get("isError"))

    def test_write_menu_updates_product_and_not_cross_tenant(self) -> None:
        created = self._create_key(scope="mcp:write_menu")
        raw = created["token"]
        call = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "update_product",
                    "arguments": {
                        "product_id": self.product_id,
                        "name": "MCP Burger Updated",
                        "price_cents": 1800,
                    },
                },
            },
        )
        self.assertEqual(call.status_code, 200, call.text)
        self.assertFalse(call.json()["result"].get("isError"))
        product = self.session.get(models.Product, self.product_id)
        self.assertEqual(product.name, "MCP Burger Updated")
        self.assertEqual(product.price_cents, 1800)

        # Tenant B product id must not be writable with A key
        other = models.Product(
            name="Other",
            price_cents=100,
            tenant_id=self.t_b.id,
            category="Main Course",
        )
        self.session.add(other)
        self.session.commit()
        self.session.refresh(other)
        deny = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "update_product",
                    "arguments": {"product_id": other.id, "price_cents": 2},
                },
            },
        )
        self.assertEqual(deny.status_code, 200)
        self.assertTrue(deny.json()["result"].get("isError"))
        self.session.refresh(other)
        self.assertEqual(other.price_cents, 100)

    def test_tenant_isolation_on_read(self) -> None:
        key_a = self._create_key(scope="mcp:read")
        # Seed an unpaid order only on tenant B
        order_b = models.Order(
            tenant_id=self.t_b.id,
            status=models.OrderStatus.pending,
            customer_name="Secret B",
        )
        self.session.add(order_b)
        self.session.commit()

        call = self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {key_a['token']}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "get_unpaid_bills", "arguments": {}},
            },
        )
        self.assertEqual(call.status_code, 200, call.text)
        payload = call.json()["result"]["structuredContent"]
        names = [o.get("customer_name") for o in payload.get("orders") or []]
        self.assertNotIn("Secret B", names)

    def test_revoke_and_disabled_tenant(self) -> None:
        created = self._create_key()
        raw = created["token"]
        rev = self.client.delete(
            f"/tenant/mcp/keys/{created['id']}",
            headers=_bearer_headers(self.owner_a),
        )
        self.assertEqual(rev.status_code, 200, rev.text)
        bad = self.client.get("/mcp", headers={"Authorization": f"Bearer {raw}"})
        self.assertEqual(bad.status_code, 401)

        created2 = self._create_key()
        self.t_a.mcp_enabled = False
        self.session.add(self.t_a)
        self.session.commit()
        off = self.client.get(
            "/mcp", headers={"Authorization": f"Bearer {created2['token']}"}
        )
        self.assertEqual(off.status_code, 403)

    def test_waiter_cannot_create_key(self) -> None:
        r = self.client.post(
            "/tenant/mcp/keys",
            headers=_bearer_headers(self.waiter_a),
            json={"name": "nope", "scope": "mcp:read"},
        )
        self.assertIn(r.status_code, (401, 403))

    def test_rate_limit_429(self) -> None:
        created = self._create_key()
        raw = created["token"]
        key = mcp_svc.get_key_by_token(self.session, raw)

        def _always_exceed(*_a, **_k):
            from fastapi import HTTPException

            raise HTTPException(
                status_code=429,
                detail="MCP rate limit exceeded",
                headers={"Retry-After": "30"},
            )

        with mock.patch.object(settings, "rate_limit_enabled", True):
            with mock.patch(
                "app.mcp_service.check_mcp_rate_limits", side_effect=_always_exceed
            ):
                call = self.client.post(
                    "/mcp",
                    headers={"Authorization": f"Bearer {raw}"},
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": "get_open_tables", "arguments": {}},
                    },
                )
        self.assertEqual(call.status_code, 429, call.text)
        # Prefer the MCP mock header; SlowAPI may also set Retry-After when limits are on.
        retry_after = call.headers.get("Retry-After")
        self.assertIsNotNone(retry_after)
        self.assertTrue(str(retry_after).isdigit(), f"Retry-After not numeric: {retry_after!r}")
        self.assertEqual(key.tenant_id, self.t_a.id)

    def test_audit_has_no_secret(self) -> None:
        created = self._create_key()
        raw = created["token"]
        self.client.post(
            "/mcp",
            headers={"Authorization": f"Bearer {raw}"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_daily_totals",
                    "arguments": {"from_date": "2026-01-01", "token": raw},
                },
            },
        )
        act = self.client.get(
            "/tenant/mcp/activity",
            headers=_bearer_headers(self.owner_a),
        )
        self.assertEqual(act.status_code, 200, act.text)
        events = act.json()["events"]
        self.assertTrue(events)
        blob = str(events)
        self.assertNotIn(raw, blob)

    def test_list_keys_active_before_revoked_and_client_config_neutral(self) -> None:
        """#538: revoked keys sort last; client_config exposes agent-neutral mcp_remote."""
        headers = _bearer_headers(self.owner_a)
        older = self._create_key(headers=headers)
        newer = self._create_key(headers=headers)
        self.assertIn("mcp_remote", newer.get("client_config") or {})
        self.assertIn("claude_desktop_mcp_remote", newer.get("client_config") or {})
        rev = self.client.delete(f"/tenant/mcp/keys/{newer['id']}", headers=headers)
        self.assertEqual(rev.status_code, 200, rev.text)

        listed = self.client.get("/tenant/mcp/keys", headers=headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        rows = listed.json()
        self.assertGreaterEqual(len(rows), 2)
        actives = [r for r in rows if r.get("active")]
        revoked = [r for r in rows if not r.get("active")]
        self.assertTrue(actives)
        self.assertTrue(revoked)
        # All active ids appear before any revoked id in the response order
        first_revoked_idx = next(i for i, r in enumerate(rows) if not r.get("active"))
        self.assertTrue(all(r.get("active") for r in rows[:first_revoked_idx]))
        self.assertTrue(all(not r.get("active") for r in rows[first_revoked_idx:]))
        self.assertIn(older["id"], {r["id"] for r in actives})
        self.assertIn(newer["id"], {r["id"] for r in revoked})


if __name__ == "__main__":
    unittest.main()
