"""Courier portal HTTP: /courier/me, /courier/orders* (#626 / docs/0124 slice 4).

Courier-scoped auth via ``security.get_current_courier_user``. Paths and behaviour
match the previous handlers in ``main.py``. Shared helpers ``publish_order_update``
and ``compute_order_status_from_items`` stay in ``main`` (lazy-imported here).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlmodel import Session, select

from . import models, security
from . import order_payment_service as order_pay_svc
from .db import get_session

router = APIRouter()


@router.get("/me")
def courier_me(
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return current courier profile and tenant context."""
    tenant = session.get(models.Tenant, current_user.tenant_id) if current_user.tenant_id else None
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "tenant_id": current_user.tenant_id,
        "tenant_name": tenant.name if tenant else None,
    }


def _courier_active_order_items(items: list[models.OrderItem]) -> list[models.OrderItem]:
    return [
        item
        for item in items
        if not item.removed_by_customer
        and item.removed_by_user_id is None
        and item.status != models.OrderItemStatus.cancelled
    ]


def _courier_item_summary(items: list[models.OrderItem]) -> str:
    active = _courier_active_order_items(items)
    return ", ".join(f"{item.quantity}× {item.product_name}" for item in active)


def _courier_effective_order_status(
    order: models.Order, all_items: list[models.OrderItem]
) -> models.OrderStatus:
    # Preserve terminal and courier-in-transit statuses; otherwise derive from items.
    from app.main import compute_order_status_from_items

    if order.status in (
        models.OrderStatus.paid,
        models.OrderStatus.cancelled,
        models.OrderStatus.out_for_delivery,
    ):
        return order.status
    return compute_order_status_from_items(all_items)


_COURIER_OPEN_STATUSES = frozenset(
    {
        models.OrderStatus.pending,
        models.OrderStatus.preparing,
        models.OrderStatus.ready,
        models.OrderStatus.out_for_delivery,
        models.OrderStatus.partially_delivered,
    }
)


def _courier_allowed_actions(
    order: models.Order,
    *,
    courier_user_id: int,
    status: models.OrderStatus,
) -> list[str]:
    """Which courier mutations the current courier may run on this order."""
    if status not in _COURIER_OPEN_STATUSES:
        return []
    assigned = getattr(order, "courier_user_id", None)
    if assigned is None:
        return [models.CourierOrderActionType.accept.value]
    if assigned != courier_user_id:
        return []
    actions: list[str] = []
    # Decline assignment only before leaving the restaurant.
    if status != models.OrderStatus.out_for_delivery:
        actions.append(models.CourierOrderActionType.reject.value)
    if status == models.OrderStatus.ready:
        actions.append(models.CourierOrderActionType.picked_up.value)
    if status in (models.OrderStatus.ready, models.OrderStatus.out_for_delivery):
        actions.append(models.CourierOrderActionType.delivered.value)
    return actions


def _courier_load_delivery_order(
    session: Session, tenant_id: int, order_id: int
) -> models.Order | None:
    return session.exec(
        select(models.Order).where(
            models.Order.id == order_id,
            models.Order.tenant_id == tenant_id,
            models.Order.deleted_at.is_(None),
            or_(
                models.Order.delivery_integration_id.is_not(None),
                models.Order.order_channel == models.OrderChannel.satisfecho_delivery,
            ),
        )
    ).first()


def _courier_pickup_context(
    session: Session, tenant_id: int
) -> tuple[str | None, str | None, float | None, float | None]:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        return None, None, None, None
    lat = float(tenant.latitude) if tenant.latitude is not None else None
    lon = float(tenant.longitude) if tenant.longitude is not None else None
    return tenant.name, tenant.address, lat, lon


def _courier_order_base_query(tenant_id: int):
    """Marketplace (integration) or first-party Satisfecho Delivery orders."""
    return (
        select(models.Order)
        .where(
            models.Order.tenant_id == tenant_id,
            models.Order.deleted_at.is_(None),
            or_(
                models.Order.delivery_integration_id.is_not(None),
                models.Order.order_channel == models.OrderChannel.satisfecho_delivery,
            ),
        )
        .order_by(models.Order.created_at.desc())
    )


def _order_channel_value(order: models.Order) -> str:
    ch = getattr(order, "order_channel", None)
    if ch is None:
        if getattr(order, "delivery_integration_id", None):
            return models.OrderChannel.marketplace.value
        return models.OrderChannel.table.value
    return ch.value if hasattr(ch, "value") else str(ch)


def _serialize_courier_order_summary(
    session: Session,
    order: models.Order,
    *,
    pickup_name: str | None,
    pickup_address: str | None,
    pickup_latitude: float | None = None,
    pickup_longitude: float | None = None,
    courier_user_id: int | None = None,
) -> dict:
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        return {}
    status = _courier_effective_order_status(order, all_items)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    row = {
        "id": order.id,
        "status": status.value,
        "customer_name": order.customer_name,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "item_summary": _courier_item_summary(all_items),
        "pickup_name": pickup_name,
        "pickup_address": pickup_address,
        "pickup_latitude": pickup_latitude,
        "pickup_longitude": pickup_longitude,
        "delivery_address": getattr(order, "delivery_address", None),
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
        "customer_phone": getattr(order, "customer_phone", None),
        "courier_user_id": getattr(order, "courier_user_id", None),
        "order_channel": _order_channel_value(order),
        "total_cents": total_cents,
    }
    if courier_user_id is not None:
        row["allowed_actions"] = _courier_allowed_actions(
            order, courier_user_id=courier_user_id, status=status
        )
    return row


def _serialize_courier_order_detail(
    session: Session,
    order: models.Order,
    *,
    pickup_name: str | None,
    pickup_address: str | None,
    pickup_latitude: float | None = None,
    pickup_longitude: float | None = None,
    courier_user_id: int | None = None,
) -> dict:
    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        return {}
    status = _courier_effective_order_status(order, all_items)
    total_cents = order_pay_svc.order_due_cents(session, order, include_tip=True)
    items_json = [
        {
            "product_name": item.product_name,
            "quantity": item.quantity,
            "notes": item.notes,
            "customization_summary": getattr(item, "customization_summary", None),
        }
        for item in active_items
    ]
    d_lat = getattr(order, "delivery_latitude", None)
    d_lon = getattr(order, "delivery_longitude", None)
    detail = {
        "id": order.id,
        "status": status.value,
        "customer_name": order.customer_name,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "item_summary": _courier_item_summary(all_items),
        "pickup_name": pickup_name,
        "pickup_address": pickup_address,
        "pickup_latitude": pickup_latitude,
        "pickup_longitude": pickup_longitude,
        "delivery_notes": order.notes,
        "delivery_address": getattr(order, "delivery_address", None),
        "delivery_latitude": float(d_lat) if d_lat is not None else None,
        "delivery_longitude": float(d_lon) if d_lon is not None else None,
        "customer_phone": getattr(order, "customer_phone", None),
        "order_channel": _order_channel_value(order),
        "courier_user_id": getattr(order, "courier_user_id", None),
        "external_order_ref": order.external_order_ref,
        "total_cents": total_cents,
        "items": items_json,
    }
    if courier_user_id is not None:
        detail["allowed_actions"] = _courier_allowed_actions(
            order, courier_user_id=courier_user_id, status=status
        )
    return detail


@router.get("/orders")
def courier_list_orders(
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List delivery orders for the courier's tenant.

    Includes assignment fields (`courier_user_id`, address, phone, totals) so the
    courier UI can split Available / Mine / Completed. Tenant-scoped only.
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    orders = session.exec(_courier_order_base_query(tenant_id)).all()
    result: list[dict] = []
    for order in orders:
        row = _serialize_courier_order_summary(
            session,
            order,
            pickup_name=pickup_name,
            pickup_address=pickup_address,
            pickup_latitude=pickup_lat,
            pickup_longitude=pickup_lon,
            courier_user_id=current_user.id,
        )
        if row:
            result.append(row)
    return result


@router.get("/orders/{order_id}")
def courier_get_order(
    order_id: int,
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return one delivery order for the courier's tenant."""
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    order = _courier_load_delivery_order(session, tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    detail = _serialize_courier_order_detail(
        session,
        order,
        pickup_name=pickup_name,
        pickup_address=pickup_address,
        pickup_latitude=pickup_lat,
        pickup_longitude=pickup_lon,
        courier_user_id=current_user.id,
    )
    if not detail:
        raise HTTPException(status_code=404, detail="Order not found")
    return detail


@router.post("/orders/{order_id}/actions")
def courier_order_action(
    order_id: int,
    body: models.CourierOrderAction,
    current_user: Annotated[models.User, Depends(security.get_current_courier_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Courier fulfillment actions: accept, reject, picked_up, delivered.

    Updates Order / OrderItem consistently with kitchen semantics:
    - accept: claim unassigned open delivery (`courier_user_id`)
    - reject: clear own assignment before pickup
    - picked_up: ready → out_for_delivery (items stay ready)
    - delivered: mark active items delivered → order completed
    """
    from app.main import compute_order_status_from_items, publish_order_update

    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    assert current_user.id is not None
    order = _courier_load_delivery_order(session, tenant_id, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    all_items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    active_items = _courier_active_order_items(all_items)
    if not active_items:
        raise HTTPException(status_code=404, detail="Order not found")

    status = _courier_effective_order_status(order, all_items)
    allowed = _courier_allowed_actions(
        order, courier_user_id=current_user.id, status=status
    )
    action = body.action.value if hasattr(body.action, "value") else str(body.action)
    if action not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Action '{action}' not allowed for this order (status={status.value})",
        )

    now = datetime.now(timezone.utc)
    if action == models.CourierOrderActionType.accept.value:
        order.courier_user_id = current_user.id
    elif action == models.CourierOrderActionType.reject.value:
        order.courier_user_id = None
    elif action == models.CourierOrderActionType.picked_up.value:
        order.status = models.OrderStatus.out_for_delivery
    elif action == models.CourierOrderActionType.delivered.value:
        for item in active_items:
            if item.status != models.OrderItemStatus.delivered:
                item.status = models.OrderItemStatus.delivered
                item.status_updated_at = now
                item.delivered_by_user_id = current_user.id
                session.add(item)
        order.status = compute_order_status_from_items(list(all_items))

    session.add(order)
    session.commit()
    session.refresh(order)

    publish_order_update(
        tenant_id,
        {
            "type": "courier_action",
            "order_id": order.id,
            "action": action,
            "status": order.status.value,
            "courier_user_id": order.courier_user_id,
            "table_name": "Satisfecho Delivery"
            if _order_channel_value(order) == models.OrderChannel.satisfecho_delivery.value
            else "Delivery",
        },
        table_id=order.table_id,
    )

    pickup_name, pickup_address, pickup_lat, pickup_lon = _courier_pickup_context(
        session, tenant_id
    )
    detail = _serialize_courier_order_detail(
        session,
        order,
        pickup_name=pickup_name,
        pickup_address=pickup_address,
        pickup_latitude=pickup_lat,
        pickup_longitude=pickup_lon,
        courier_user_id=current_user.id,
    )
    if not detail:
        raise HTTPException(status_code=404, detail="Order not found")
    return detail
