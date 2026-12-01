"""Strict must-pay-to-close policy (#465).

When the tenant master setting is on, staff cannot close a table with an unpaid
active order, soft-delete an unpaid order, or mark an unpaid order completed for
channels in scope. Owner/admin may override with password when allowed.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from . import models, security
from .order_audit import record_order_change

ACTION_STRICT_MUST_PAY_OVERRIDE = "strict_must_pay_override"

# Stable API code for SPA (409 body may be string or {code, message}).
ERROR_CODE = "strict_must_pay_required"


def order_is_unpaid(order: models.Order) -> bool:
    """True when the order has not been marked paid."""
    if order.paid_at is not None:
        return False
    if order.status == models.OrderStatus.paid:
        return False
    return True


def order_has_billable_items(session: Session, order_id: int) -> bool:
    """True when the order has at least one non-removed, non-cancelled line."""
    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order_id)
    ).all()
    for it in items:
        if it.removed_by_customer:
            continue
        if it.removed_by_user_id is not None:
            continue
        if it.status == models.OrderItemStatus.cancelled:
            continue
        return True
    return False


def is_take_away_table(table: models.Table | None) -> bool:
    """Match take-away / home-ordering table names used elsewhere in the API."""
    if table is None:
        return False
    name = (table.name or "").strip().lower()
    return name in ("take away", "home ordering", "takeaway", "take-away")


def resolve_channel_bucket(
    session: Session, order: models.Order
) -> str:
    """Return ``dine_in``, ``takeaway``, or ``delivery`` for policy matching."""
    ch = getattr(order, "order_channel", None)
    ch_val = ch.value if isinstance(ch, models.OrderChannel) else (ch or "")
    if ch_val in (
        models.OrderChannel.satisfecho_delivery.value,
        models.OrderChannel.marketplace.value,
    ):
        return "delivery"
    table = None
    if order.table_id is not None:
        table = session.get(models.Table, order.table_id)
    if is_take_away_table(table):
        return "takeaway"
    return "dine_in"


def channel_in_scope(tenant: models.Tenant, bucket: str) -> bool:
    if not bool(getattr(tenant, "strict_must_pay_to_close", False)):
        return False
    if bucket == "delivery":
        return bool(getattr(tenant, "strict_must_pay_delivery", False))
    if bucket == "takeaway":
        return bool(getattr(tenant, "strict_must_pay_takeaway", True))
    return bool(getattr(tenant, "strict_must_pay_dine_in", True))


def policy_applies_to_order(
    session: Session, tenant: models.Tenant | None, order: models.Order
) -> bool:
    if tenant is None:
        return False
    if not order_is_unpaid(order):
        return False
    if not order_has_billable_items(session, order.id):
        return False
    bucket = resolve_channel_bucket(session, order)
    return channel_in_scope(tenant, bucket)


def _detail(message: str) -> dict[str, str]:
    return {"code": ERROR_CODE, "message": message}


def raise_blocked(message: str | None = None) -> None:
    raise HTTPException(
        status_code=409,
        detail=_detail(
            message
            or "Order must be paid before this action (strict must-pay-to-close)."
        ),
    )


def try_owner_admin_override(
    *,
    session: Session,
    tenant: models.Tenant,
    current_user: models.User,
    order: models.Order,
    override_password: str | None,
    action: str,
) -> bool:
    """
    Return True if override accepted and audited.
    Raise 403 if password wrong / role not allowed when override was attempted.
    Return False when no password supplied (caller should raise 409).
    """
    pw = (override_password or "").strip()
    if not pw:
        return False
    if not bool(getattr(tenant, "strict_must_pay_allow_override", True)):
        raise HTTPException(
            status_code=403,
            detail=_detail(
                "Strict must-pay override is disabled for this restaurant."
            ),
        )
    if current_user.role not in (models.UserRole.owner, models.UserRole.admin):
        raise HTTPException(
            status_code=403,
            detail=_detail(
                "Only owner or admin may override strict must-pay-to-close."
            ),
        )
    if not security.verify_password(pw, current_user.hashed_password):
        raise HTTPException(
            status_code=403,
            detail=_detail("Incorrect password for must-pay override."),
        )
    bucket = resolve_channel_bucket(session, order)
    record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=order.id,
        actor_user_id=current_user.id,
        action=ACTION_STRICT_MUST_PAY_OVERRIDE,
        summary=f"Strict must-pay override: {action}",
        payload={
            "action": action,
            "channel_bucket": bucket,
            "order_status": order.status.value if order.status else None,
        },
    )
    return True


def enforce_or_override(
    *,
    session: Session,
    tenant: models.Tenant | None,
    current_user: models.User,
    order: models.Order,
    override_password: str | None,
    action: str,
) -> None:
    """No-op when policy does not apply; else override or raise 409."""
    if not policy_applies_to_order(session, tenant, order):
        return
    assert tenant is not None
    if try_owner_admin_override(
        session=session,
        tenant=tenant,
        current_user=current_user,
        order=order,
        override_password=override_password,
        action=action,
    ):
        return
    raise_blocked()


def settings_dict(tenant: models.Tenant) -> dict[str, Any]:
    """Public flags for Settings / order-payment-policy (no secrets)."""
    return {
        "strict_must_pay_to_close": bool(
            getattr(tenant, "strict_must_pay_to_close", False)
        ),
        "strict_must_pay_dine_in": bool(
            getattr(tenant, "strict_must_pay_dine_in", True)
        ),
        "strict_must_pay_takeaway": bool(
            getattr(tenant, "strict_must_pay_takeaway", True)
        ),
        "strict_must_pay_delivery": bool(
            getattr(tenant, "strict_must_pay_delivery", False)
        ),
        "strict_must_pay_allow_override": bool(
            getattr(tenant, "strict_must_pay_allow_override", True)
        ),
    }
