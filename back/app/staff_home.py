"""Tenant staff home landing mode (#510, #523).

Default stays the staff dashboard. Owners may opt into the tables floor canvas
or the Waiter floor so table-service sites land on seating after login / brand home.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import models

STAFF_HOME_DASHBOARD = "dashboard"
STAFF_HOME_TABLES_CANVAS = "tables_canvas"
STAFF_HOME_WAITER_FLOOR = "waiter_floor"
VALID_STAFF_HOME_MODES = frozenset(
    {
        STAFF_HOME_DASHBOARD,
        STAFF_HOME_TABLES_CANVAS,
        STAFF_HOME_WAITER_FLOOR,
    }
)


def normalize_staff_home_mode(raw: str | None) -> str:
    mode = (raw or "").strip().lower()
    if mode in VALID_STAFF_HOME_MODES:
        return mode
    return STAFF_HOME_DASHBOARD


def tenant_staff_home_mode(tenant: "models.Tenant | None") -> str:
    if tenant is None:
        return STAFF_HOME_DASHBOARD
    return normalize_staff_home_mode(getattr(tenant, "staff_home_mode", None))
