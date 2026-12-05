"""Dish-ready floor alerts for waiters (#496 / #497).

When kitchen/bar marks a line (or ticket) ready, emit a dedicated WebSocket
event so floor staff hear a distinct sound on any staff route.

#497 adds optional mass broadcast (off by default) and kitchen pickup-notice
re-pings that reuse the same sound/vibrate path and targeting rules.
"""

from __future__ import annotations

import time
from typing import Any

from sqlmodel import Session

from . import models

DISH_READY_SOUND_PRESETS = frozenset({"chime", "bell", "double"})
DEFAULT_DISH_READY_SOUND = "chime"
PICKUP_NOTICE_COOLDOWN_SEC = 20

# In-process cooldown for pickup notice: (tenant_id, order_id) -> monotonic expiry
_pickup_notice_until: dict[tuple[int, int], float] = {}


def normalize_dish_ready_sound(raw: Any) -> str:
    if not isinstance(raw, str):
        return DEFAULT_DISH_READY_SOUND
    key = raw.strip().lower()
    if key in DISH_READY_SOUND_PRESETS:
        return key
    return DEFAULT_DISH_READY_SOUND


def resolve_effective_waiter(
    session: Session, table: models.Table | None
) -> tuple[int | None, str | None]:
    """Table assigned waiter, else floor default waiter."""
    if table is None:
        return None, None
    effective_id = table.assigned_waiter_id
    if not effective_id and table.floor_id:
        floor = session.get(models.Floor, table.floor_id)
        if floor:
            effective_id = floor.default_waiter_id
    name = None
    if effective_id:
        waiter = session.get(models.User, effective_id)
        if waiter:
            name = waiter.full_name or waiter.email
    return effective_id, name


def tenant_dish_ready_enabled(tenant: models.Tenant | None) -> bool:
    if tenant is None:
        return True
    return bool(getattr(tenant, "dish_ready_alert_enabled", True))


def tenant_dish_ready_broadcast(tenant: models.Tenant | None) -> bool:
    """Mass broadcast to all floor roles; default off (#497)."""
    if tenant is None:
        return False
    return bool(getattr(tenant, "dish_ready_alert_broadcast", False))


def should_target_floor_user(
    *,
    role: str | None,
    user_id: int | None,
    assigned_waiter_id: int | None,
    broadcast: bool,
) -> bool:
    """Client targeting rules (also unit-tested).

    - broadcast on: all floor roles (waiter, receptionist, owner, admin)
    - broadcast off + assigned: that waiter + owner/admin
    - broadcast off + unassigned: owner/admin only (no mass ping)
    """
    r = (role or "").strip().lower()
    floor = r in {"waiter", "receptionist", "owner", "admin"}
    if not floor:
        return False
    is_manager = r in {"owner", "admin"}
    if broadcast:
        return True
    if assigned_waiter_id is not None and assigned_waiter_id > 0:
        return user_id == assigned_waiter_id or is_manager
    return is_manager


def _alert_prefs(tenant: models.Tenant | None) -> tuple[str, bool, bool]:
    sound = normalize_dish_ready_sound(
        getattr(tenant, "dish_ready_alert_sound", None) if tenant else None
    )
    vibrate = (
        bool(getattr(tenant, "dish_ready_alert_vibrate", True)) if tenant else True
    )
    broadcast = tenant_dish_ready_broadcast(tenant)
    return sound, vibrate, broadcast


def build_dish_ready_payload(
    *,
    session: Session,
    tenant: models.Tenant | None,
    order: models.Order,
    table: models.Table | None,
    actor_user_id: int | None,
    item_ids: list[int] | None = None,
) -> dict[str, Any] | None:
    """Return WS payload for item_ready / items_ready, or None if disabled."""
    if not tenant_dish_ready_enabled(tenant):
        return None

    waiter_id, waiter_name = resolve_effective_waiter(session, table)
    sound, vibrate, broadcast = _alert_prefs(tenant)
    ids = [i for i in (item_ids or []) if i is not None]
    payload: dict[str, Any] = {
        "type": "item_ready" if len(ids) == 1 else "items_ready",
        "order_id": order.id,
        "table_id": order.table_id,
        "table_name": table.name if table else "Unknown",
        "status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "assigned_waiter_id": waiter_id,
        "assigned_waiter_name": waiter_name,
        "actor_user_id": actor_user_id,
        "sound": sound,
        "vibrate": vibrate,
        "broadcast": broadcast,
        "item_ids": ids,
    }
    if len(ids) == 1:
        payload["item_id"] = ids[0]
    return payload


def pickup_notice_cooldown_remaining(
    tenant_id: int, order_id: int, *, now: float | None = None
) -> float:
    """Seconds left in cooldown, or 0 if free."""
    key = (tenant_id, order_id)
    until = _pickup_notice_until.get(key)
    if until is None:
        return 0.0
    t = time.monotonic() if now is None else now
    left = until - t
    if left <= 0:
        _pickup_notice_until.pop(key, None)
        return 0.0
    return left


def mark_pickup_notice_sent(
    tenant_id: int,
    order_id: int,
    *,
    cooldown_sec: float = PICKUP_NOTICE_COOLDOWN_SEC,
    now: float | None = None,
) -> None:
    t = time.monotonic() if now is None else now
    _pickup_notice_until[(tenant_id, order_id)] = t + cooldown_sec


def clear_pickup_notice_cooldowns() -> None:
    """Test helper."""
    _pickup_notice_until.clear()


def build_pickup_notice_payload(
    *,
    session: Session,
    tenant: models.Tenant | None,
    order: models.Order,
    table: models.Table | None,
    actor_user_id: int | None,
    item_ids: list[int] | None = None,
) -> dict[str, Any]:
    """WS payload for deliberate kitchen/bar floor re-ping (#497).

    Always builds (even if auto dish-ready alerts are disabled) so kitchen can
    still call the floor when food is waiting.
    """
    waiter_id, waiter_name = resolve_effective_waiter(session, table)
    sound, vibrate, broadcast = _alert_prefs(tenant)
    ids = [i for i in (item_ids or []) if i is not None]
    return {
        "type": "pickup_notice",
        "order_id": order.id,
        "table_id": order.table_id,
        "table_name": table.name if table else "Unknown",
        "status": order.status.value if hasattr(order.status, "value") else str(order.status),
        "assigned_waiter_id": waiter_id,
        "assigned_waiter_name": waiter_name,
        "actor_user_id": actor_user_id,
        "sound": sound,
        "vibrate": vibrate,
        "broadcast": broadcast,
        "item_ids": ids,
    }
