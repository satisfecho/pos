"""Virgin deploy bootstrap: cheap COUNT(*) instead of loading all users/tenants (#553)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app import models
from app.owner_signup import get_virgin_bootstrap_tenant


def _exec_side_effect(user_n: int, tenant_n: int, tenant: models.Tenant | None):
    """session.exec(...).one() / .first() for the three helper queries."""

    def _side_effect(_stmt):
        result = MagicMock()
        call_i = _side_effect.n
        _side_effect.n += 1
        if call_i == 0:
            result.one.return_value = user_n
        elif call_i == 1:
            result.one.return_value = tenant_n
        else:
            result.first.return_value = tenant
        return result

    _side_effect.n = 0
    return _side_effect


class TestVirginBootstrapTenant(unittest.TestCase):
    def test_returns_sole_tenant_when_zero_users(self):
        tenant = models.Tenant(id=1, name="Demo Restaurant")
        session = MagicMock()
        session.exec.side_effect = _exec_side_effect(0, 1, tenant)
        self.assertIs(get_virgin_bootstrap_tenant(session), tenant)
        self.assertEqual(session.exec.call_count, 3)

    def test_none_when_users_exist(self):
        session = MagicMock()
        session.exec.side_effect = _exec_side_effect(5, 1, models.Tenant(id=1, name="X"))
        self.assertIsNone(get_virgin_bootstrap_tenant(session))
        # Short-circuit: no tenant count / fetch when users already exist
        self.assertEqual(session.exec.call_count, 1)

    def test_none_when_zero_tenants(self):
        session = MagicMock()
        session.exec.side_effect = _exec_side_effect(0, 0, None)
        self.assertIsNone(get_virgin_bootstrap_tenant(session))
        self.assertEqual(session.exec.call_count, 2)

    def test_none_when_multiple_tenants(self):
        session = MagicMock()
        session.exec.side_effect = _exec_side_effect(0, 3, None)
        self.assertIsNone(get_virgin_bootstrap_tenant(session))
        self.assertEqual(session.exec.call_count, 2)


if __name__ == "__main__":
    unittest.main()
