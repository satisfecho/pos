"""Waiter floor tenant settings helpers (#547)."""

from __future__ import annotations

WAITER_FLOOR_RECENT_ORDERS_DEFAULT = 5
WAITER_FLOOR_RECENT_ORDERS_MIN = 0
WAITER_FLOOR_RECENT_ORDERS_MAX = 20


def clamp_waiter_floor_recent_orders_limit(value: int | None) -> int:
    """Clamp history row count to 0-20; None / invalid → default 5."""
    if value is None:
        return WAITER_FLOOR_RECENT_ORDERS_DEFAULT
    try:
        n = int(value)
    except (TypeError, ValueError):
        return WAITER_FLOOR_RECENT_ORDERS_DEFAULT
    return max(WAITER_FLOOR_RECENT_ORDERS_MIN, min(WAITER_FLOOR_RECENT_ORDERS_MAX, n))


def tenant_waiter_floor_recent_orders_limit(tenant) -> int:
    if tenant is None:
        return WAITER_FLOOR_RECENT_ORDERS_DEFAULT
    raw = getattr(tenant, "waiter_floor_recent_orders_limit", None)
    return clamp_waiter_floor_recent_orders_limit(raw)
