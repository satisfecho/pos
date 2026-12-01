"""Append-only tenant activity audit for owners (security / ops). Minimal PII; no secrets."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session

from . import models

ACTION_LOGIN_OK = "login_ok"
ACTION_LOGIN_FAIL = "login_fail"
ACTION_USER_CREATE = "user_create"
ACTION_USER_DELETE = "user_delete"
ACTION_USER_ROLE_CHANGE = "user_role_change"
ACTION_TABLE_JOIN = "table_join"
ACTION_TABLE_UNJOIN = "table_unjoin"
ACTION_CASH_SETTINGS_CHANGE = "cash_settings_change"

CATEGORY_ACTIONS: dict[str, frozenset[str]] = {
    "login": frozenset({ACTION_LOGIN_OK, ACTION_LOGIN_FAIL}),
    "staff": frozenset(
        {ACTION_USER_CREATE, ACTION_USER_DELETE, ACTION_USER_ROLE_CHANGE}
    ),
    "floor": frozenset({ACTION_TABLE_JOIN, ACTION_TABLE_UNJOIN}),
    "cash": frozenset({ACTION_CASH_SETTINGS_CHANGE}),
}

CASH_SETTING_FIELDS: tuple[str, ...] = (
    "immediate_payment_required",
    "strict_must_pay_to_close",
    "strict_must_pay_dine_in",
    "strict_must_pay_takeaway",
    "strict_must_pay_delivery",
    "strict_must_pay_allow_override",
    "unmark_paid_roles",
    "unmark_paid_managers_only",
    "delete_paid_orders_owner_only",
    "fiscal_mode",
    "require_staff_otp",
)


def mask_email(email: str | None) -> str:
    """Hide most of the local part; keep domain for owner review."""
    raw = (email or "").strip().lower()
    if not raw or "@" not in raw:
        return "(unknown)"
    local, _, domain = raw.partition("@")
    if len(local) <= 1:
        hint = "*"
    elif len(local) == 2:
        hint = local[0] + "*"
    else:
        hint = local[0] + "***" + local[-1]
    return f"{hint}@{domain}"


def snapshot_cash_settings(tenant: models.Tenant) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in CASH_SETTING_FIELDS:
        if hasattr(tenant, key):
            val = getattr(tenant, key)
            if isinstance(val, list):
                out[key] = list(val)
            else:
                out[key] = val
    return out


def diff_cash_settings(
    before: dict[str, Any], after: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    changed: dict[str, dict[str, Any]] = {}
    for key in CASH_SETTING_FIELDS:
        if key not in before and key not in after:
            continue
        b = before.get(key)
        a = after.get(key)
        if b != a:
            changed[key] = {"from": b, "to": a}
    return changed


def record_activity(
    session: Session,
    *,
    tenant_id: int,
    actor_user_id: int | None,
    action: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> models.TenantActivityEvent:
    """Insert one activity row. Caller commits with the business transaction."""
    clean_action = (action or "").strip()[:64] or "unknown"
    clean_summary = (summary or "").strip()[:500]
    event = models.TenantActivityEvent(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action=clean_action,
        summary=clean_summary,
        payload=payload,
        created_at=datetime.now(timezone.utc),
    )
    session.add(event)
    return event


def event_to_dict(
    event: models.TenantActivityEvent,
    *,
    actor_name: str | None = None,
) -> dict[str, Any]:
    return {
        "id": event.id,
        "actor_user_id": event.actor_user_id,
        "actor_name": actor_name,
        "action": event.action,
        "summary": event.summary,
        "payload": event.payload,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
