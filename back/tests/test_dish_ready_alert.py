"""Unit tests for dish-ready floor alert helpers (#496 / #497)."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from app import dish_ready_alert as svc
from app import models


class DishReadyAlertHelpersTest(unittest.TestCase):
    def setUp(self):
        svc.clear_pickup_notice_cooldowns()

    def test_normalize_sound_presets(self):
        self.assertEqual(svc.normalize_dish_ready_sound("chime"), "chime")
        self.assertEqual(svc.normalize_dish_ready_sound("BELL"), "bell")
        self.assertEqual(svc.normalize_dish_ready_sound("double"), "double")
        self.assertEqual(svc.normalize_dish_ready_sound("nope"), "chime")
        self.assertEqual(svc.normalize_dish_ready_sound(None), "chime")

    def test_disabled_tenant_returns_none_payload(self):
        tenant = SimpleNamespace(
            dish_ready_alert_enabled=False,
            dish_ready_alert_sound="bell",
            dish_ready_alert_vibrate=True,
            dish_ready_alert_broadcast=False,
        )
        order = SimpleNamespace(id=9, table_id=3, status=models.OrderStatus.ready)
        session = MagicMock()
        payload = svc.build_dish_ready_payload(
            session=session,
            tenant=tenant,
            order=order,
            table=None,
            actor_user_id=1,
            item_ids=[42],
        )
        self.assertIsNone(payload)

    def test_single_item_payload(self):
        tenant = SimpleNamespace(
            dish_ready_alert_enabled=True,
            dish_ready_alert_sound="bell",
            dish_ready_alert_vibrate=False,
            dish_ready_alert_broadcast=True,
        )
        order = SimpleNamespace(id=9, table_id=3, status=models.OrderStatus.ready)
        table = SimpleNamespace(
            name="T01",
            assigned_waiter_id=7,
            floor_id=None,
            tenant_id=1,
        )
        waiter = SimpleNamespace(full_name="Ada", email="ada@test.local", tenant_id=1)
        session = MagicMock()
        session.get.return_value = waiter

        payload = svc.build_dish_ready_payload(
            session=session,
            tenant=tenant,
            order=order,
            table=table,
            actor_user_id=12,
            item_ids=[42],
        )
        assert payload is not None
        self.assertEqual(payload["type"], "item_ready")
        self.assertEqual(payload["item_id"], 42)
        self.assertEqual(payload["item_ids"], [42])
        self.assertEqual(payload["assigned_waiter_id"], 7)
        self.assertEqual(payload["assigned_waiter_name"], "Ada")
        self.assertEqual(payload["sound"], "bell")
        self.assertFalse(payload["vibrate"])
        self.assertTrue(payload["broadcast"])
        self.assertEqual(payload["actor_user_id"], 12)

    def test_multi_item_payload_type(self):
        tenant = SimpleNamespace(
            dish_ready_alert_enabled=True,
            dish_ready_alert_sound="chime",
            dish_ready_alert_vibrate=True,
            dish_ready_alert_broadcast=False,
        )
        order = SimpleNamespace(id=1, table_id=None, status=models.OrderStatus.ready)
        payload = svc.build_dish_ready_payload(
            session=MagicMock(),
            tenant=tenant,
            order=order,
            table=None,
            actor_user_id=None,
            item_ids=[1, 2],
        )
        assert payload is not None
        self.assertEqual(payload["type"], "items_ready")
        self.assertEqual(payload["item_ids"], [1, 2])
        self.assertFalse(payload["broadcast"])

    def test_targeting_assigned_no_broadcast(self):
        self.assertTrue(
            svc.should_target_floor_user(
                role="waiter", user_id=7, assigned_waiter_id=7, broadcast=False
            )
        )
        self.assertFalse(
            svc.should_target_floor_user(
                role="waiter", user_id=8, assigned_waiter_id=7, broadcast=False
            )
        )
        self.assertTrue(
            svc.should_target_floor_user(
                role="owner", user_id=1, assigned_waiter_id=7, broadcast=False
            )
        )
        self.assertFalse(
            svc.should_target_floor_user(
                role="receptionist", user_id=9, assigned_waiter_id=7, broadcast=False
            )
        )

    def test_targeting_broadcast_all_floor(self):
        self.assertTrue(
            svc.should_target_floor_user(
                role="waiter", user_id=8, assigned_waiter_id=7, broadcast=True
            )
        )
        self.assertTrue(
            svc.should_target_floor_user(
                role="receptionist", user_id=9, assigned_waiter_id=None, broadcast=True
            )
        )
        self.assertFalse(
            svc.should_target_floor_user(
                role="kitchen", user_id=3, assigned_waiter_id=None, broadcast=True
            )
        )

    def test_targeting_unassigned_no_broadcast_managers_only(self):
        self.assertTrue(
            svc.should_target_floor_user(
                role="admin", user_id=1, assigned_waiter_id=None, broadcast=False
            )
        )
        self.assertFalse(
            svc.should_target_floor_user(
                role="waiter", user_id=8, assigned_waiter_id=None, broadcast=False
            )
        )
        self.assertFalse(
            svc.should_target_floor_user(
                role="receptionist", user_id=9, assigned_waiter_id=None, broadcast=False
            )
        )

    def test_pickup_notice_payload(self):
        tenant = SimpleNamespace(
            dish_ready_alert_enabled=False,  # auto alerts off; notice still builds
            dish_ready_alert_sound="double",
            dish_ready_alert_vibrate=True,
            dish_ready_alert_broadcast=False,
        )
        order = SimpleNamespace(id=5, table_id=2, status=models.OrderStatus.preparing)
        table = SimpleNamespace(name="T02", assigned_waiter_id=None, floor_id=None)
        payload = svc.build_pickup_notice_payload(
            session=MagicMock(),
            tenant=tenant,
            order=order,
            table=table,
            actor_user_id=99,
            item_ids=[10, 11],
        )
        self.assertEqual(payload["type"], "pickup_notice")
        self.assertEqual(payload["item_ids"], [10, 11])
        self.assertEqual(payload["sound"], "double")
        self.assertFalse(payload["broadcast"])
        self.assertEqual(payload["actor_user_id"], 99)

    def test_pickup_notice_cooldown(self):
        self.assertEqual(svc.pickup_notice_cooldown_remaining(1, 9), 0.0)
        svc.mark_pickup_notice_sent(1, 9, cooldown_sec=20.0, now=100.0)
        self.assertAlmostEqual(
            svc.pickup_notice_cooldown_remaining(1, 9, now=105.0), 15.0, places=3
        )
        self.assertEqual(svc.pickup_notice_cooldown_remaining(1, 9, now=121.0), 0.0)


if __name__ == "__main__":
    unittest.main()
