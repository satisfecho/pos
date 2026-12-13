"""Append-only order change audit events (#473). No secrets / minimal PII in payloads."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session

from . import models

# Known actions written by staff cash-control and item paths.
ACTION_MARK_PAID = "mark_paid"
ACTION_UNMARK_PAID = "unmark_paid"
ACTION_SOFT_DELETE = "soft_delete"
ACTION_PAYMENT_ADD = "payment_add"
ACTION_PAYMENT_VOID = "payment_void"
ACTION_ITEM_CANCEL = "item_cancel"
ACTION_ITEM_REMOVE = "item_remove"
ACTION_ITEM_EDIT = "item_edit"
ACTION_ITEM_REPLACE = "item_replace"
ACTION_COMBINE_ORDERS = "combine_orders"


def record_order_change(
    session: Session,
    *,
    tenant_id: int,
    order_id: int,
    actor_user_id: int | None,
    action: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> models.OrderChangeEvent:
    """Insert one audit row. Caller commits with the business transaction."""
    clean_action = (action or "").strip()[:64] or "unknown"
    clean_summary = (summary or "").strip()[:500]
    event = models.OrderChangeEvent(
        tenant_id=tenant_id,
        order_id=order_id,
        actor_user_id=actor_user_id,
        action=clean_action,
        summary=clean_summary,
        payload=payload,
        created_at=datetime.now(timezone.utc),
    )
    session.add(event)
    return event


def event_to_dict(
    event: models.OrderChangeEvent,
    *,
    actor_name: str | None = None,
) -> dict[str, Any]:
    """Public JSON shape for staff audit APIs (no secrets)."""
    return {
        "id": event.id,
        "order_id": event.order_id,
        "actor_user_id": event.actor_user_id,
        "actor_name": actor_name,
        "action": event.action,
        "summary": event.summary,
        "payload": event.payload,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }
