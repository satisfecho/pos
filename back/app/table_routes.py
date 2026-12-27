"""Staff tables + table session APIs (#633 / docs/0124 slice 10).

Paths stay under ``/tables`` and ``/table-groups``. Permission-gated via
``TABLE_READ`` / ``TABLE_WRITE`` / ``TABLE_ACTIVATE`` / ``ORDER_*``.
Behaviour matches the previous handlers in ``main.py``.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from . import models
from . import order_audit as order_audit_svc
from . import order_payment_service as order_pay_svc
from . import platform_activation as platform_activation_svc
from . import strict_must_pay as strict_must_pay_svc
from . import table_cart as table_cart_svc
from . import tenant_activity as tenant_activity_svc
from .api_errors import api_error_payload
from .db import get_session
from .fiscal_invoice_service import assert_order_fiscally_mutable
from .language_service import get_requested_language
from .permissions import Permission, require_permission
from .rate_limits import admin_user_limit
from .table_helpers import (
    append_table_group_fields,
    get_tenant_user,
    group_member_table_ids,
    require_tenant_floor,
    table_has_live_party,
    table_has_reservation_status,
    tables_in_group,
    merge_operational_statuses,
    merge_payment_statuses,
    merge_table_statuses,
)

router = APIRouter()
groups_router = APIRouter()


@router.get("")
@admin_user_limit()
def list_tables(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == current_user.tenant_id)
    ).all()

    # Resolve assigned waiter names (table-level and floor-level fallback)
    waiter_ids = set()
    floor_ids = set()
    for t in tables:
        if t.assigned_waiter_id:
            waiter_ids.add(t.assigned_waiter_id)
        if t.floor_id:
            floor_ids.add(t.floor_id)

    # Get floors for fallback waiter (tenant-scoped so a planted floor_id cannot leak)
    floor_waiter_map: dict[int, int | None] = {}
    if floor_ids:
        floors = session.exec(
            select(models.Floor).where(
                models.Floor.id.in_(floor_ids),
                models.Floor.tenant_id == current_user.tenant_id,
            )
        ).all()
        for f in floors:
            floor_waiter_map[f.id] = f.default_waiter_id
            if f.default_waiter_id:
                waiter_ids.add(f.default_waiter_id)

    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(
                models.User.id.in_(waiter_ids),
                models.User.tenant_id == current_user.tenant_id,
            )
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    result = []
    for t in tables:
        d = t.model_dump()
        assigned_id = t.assigned_waiter_id if t.assigned_waiter_id in waiter_map else None
        if t.assigned_waiter_id and assigned_id is None:
            d["assigned_waiter_id"] = None
        effective_waiter_id = assigned_id or floor_waiter_map.get(t.floor_id)
        if effective_waiter_id and effective_waiter_id not in waiter_map:
            effective_waiter_id = None
        d["assigned_waiter_name"] = waiter_map.get(assigned_id) if assigned_id else None
        d["effective_waiter_id"] = effective_waiter_id
        d["effective_waiter_name"] = waiter_map.get(effective_waiter_id) if effective_waiter_id else None
        append_table_group_fields(session, current_user.tenant_id, t, d)
        result.append(d)
    return result

@router.get("/with-status")
@admin_user_limit()
def list_tables_with_status(
    request: Request,
    response: Response,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List tables with computed status: available, reserved, or occupied.

    Each row includes ``operational_status`` for table **surface fill** (service pipeline only):
    available, reserved, occupied (seated/session without an in-flight kitchen order),
    open_order (active order not yet kitchen-ready), or ready_to_serve (order ``ready`` or
    ``completed`` — kitchen/service done; payment may still be pending).
    Payment/collection is separate: ``payment_status`` is ``none``, ``pending`` (bill or
    payment requested on the active order), or ``paid`` (table still links to a paid order
    while staff clears the session — chip only; often absent once the table is released).
    Reserved tables may include ``upcoming_reservation`` when the booking is still in the future.
    """
    tables = session.exec(
        select(models.Table).where(models.Table.tenant_id == current_user.tenant_id)
    ).all()
    today_utc = datetime.now(timezone.utc).date()
    now_utc = datetime.now(timezone.utc).time()

    waiter_ids = set()
    floor_ids = set()
    for t in tables:
        if t.assigned_waiter_id:
            waiter_ids.add(t.assigned_waiter_id)
        if t.floor_id:
            floor_ids.add(t.floor_id)

    floor_waiter_map: dict[int, int | None] = {}
    if floor_ids:
        floors = session.exec(
            select(models.Floor).where(
                models.Floor.id.in_(floor_ids),
                models.Floor.tenant_id == current_user.tenant_id,
            )
        ).all()
        for f in floors:
            floor_waiter_map[f.id] = f.default_waiter_id
            if f.default_waiter_id:
                waiter_ids.add(f.default_waiter_id)

    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(
                models.User.id.in_(waiter_ids),
                models.User.tenant_id == current_user.tenant_id,
            )
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    _in_flight_order_statuses = (
        models.OrderStatus.pending,
        models.OrderStatus.preparing,
        models.OrderStatus.ready,
        models.OrderStatus.partially_delivered,
        models.OrderStatus.completed,
    )

    result = []
    for table in tables:
        # Prefer the table's shared session order (same as get_current_order); a bare
        # .first() can pick another row when multiple in-flight orders exist on the table.
        active_order = None
        if table.active_order_id:
            cand = session.get(models.Order, table.active_order_id)
            if (
                cand
                and cand.table_id == table.id
                and cand.deleted_at is None
                and cand.status in _in_flight_order_statuses
            ):
                active_order = cand
        if active_order is None:
            active_order = session.exec(
                select(models.Order)
                .where(
                    models.Order.table_id == table.id,
                    models.Order.deleted_at.is_(None),
                    models.Order.status.in_(_in_flight_order_statuses),
                )
                .order_by(models.Order.id.desc())
            ).first()
        seated_here = session.exec(
            select(models.Reservation).where(
                models.Reservation.table_id == table.id,
                models.Reservation.status == models.ReservationStatus.seated,
            )
        ).first()
        upcoming_reservation = None
        payment_status = "none"
        if table.is_active or active_order or seated_here:
            status = "occupied"
            if active_order:
                # Service-only fill: kitchen phase, not payment/bill state.
                if active_order.status in (
                    models.OrderStatus.ready,
                    models.OrderStatus.completed,
                ):
                    operational_status = "ready_to_serve"
                else:
                    operational_status = "open_order"
                if active_order.bill_requested_at is not None:
                    payment_status = "pending"
            else:
                operational_status = "occupied"
        else:
            reserved_here = session.exec(
                select(models.Reservation).where(
                    models.Reservation.table_id == table.id,
                    models.Reservation.status == models.ReservationStatus.booked,
                    models.Reservation.reservation_date >= today_utc,
                )
            ).first()
            status = "reserved" if reserved_here else "available"
            operational_status = "reserved" if reserved_here else "available"
            if reserved_here and (
                reserved_here.reservation_date > today_utc or reserved_here.reservation_time > now_utc
            ):
                upcoming_reservation = {
                    "reservation_id": reserved_here.id,
                    "reservation_time": reserved_here.reservation_time.strftime("%H:%M"),
                    "customer_name": reserved_here.customer_name or "",
                }
        assigned_id = table.assigned_waiter_id if table.assigned_waiter_id in waiter_map else None
        effective_waiter_id = assigned_id or floor_waiter_map.get(table.floor_id)
        if effective_waiter_id and effective_waiter_id not in waiter_map:
            effective_waiter_id = None

        if payment_status == "none" and table.active_order_id:
            linked = session.get(models.Order, table.active_order_id)
            if linked and linked.tenant_id == current_user.tenant_id and linked.deleted_at is None:
                if linked.status == models.OrderStatus.paid and linked.paid_at is not None:
                    payment_status = "paid"
                elif linked.bill_requested_at is not None and linked.status not in (
                    models.OrderStatus.paid,
                    models.OrderStatus.cancelled,
                ):
                    payment_status = "pending"

        row = {
            "id": table.id,
            "name": table.name,
            "token": table.token,
            "tenant_id": table.tenant_id,
            "floor_id": table.floor_id,
            "x_position": table.x_position,
            "y_position": table.y_position,
            "rotation": table.rotation,
            "shape": table.shape,
            "width": table.width,
            "height": table.height,
            "seat_count": table.seat_count,
            "status": status,
            "operational_status": operational_status,
            "payment_status": payment_status,
            "is_active": table.is_active,
            "active_order_id": table.active_order_id,
            "activated_at": table.activated_at.isoformat() if table.activated_at else None,
            "assigned_waiter_id": assigned_id,
            "assigned_waiter_name": waiter_map.get(assigned_id) if assigned_id else None,
            "effective_waiter_id": effective_waiter_id,
            "effective_waiter_name": waiter_map.get(effective_waiter_id) if effective_waiter_id else None,
        }
        if upcoming_reservation is not None:
            row["upcoming_reservation"] = upcoming_reservation
        append_table_group_fields(session, current_user.tenant_id, table, row)
        result.append(row)

    # Merge status across joined tables so the canvas shows one coherent party state.
    group_to_indices: dict[int, list[int]] = {}
    for i, table in enumerate(tables):
        if table.id is None or not table.table_group_id:
            continue
        group_to_indices.setdefault(table.table_group_id, []).append(i)

    for _gid, indices in group_to_indices.items():
        if len(indices) < 2:
            continue
        op_stats = [result[i]["operational_status"] for i in indices]
        st_stats = [result[i]["status"] for i in indices]
        pay_stats = [result[i].get("payment_status", "none") for i in indices]
        merged_op = merge_operational_statuses(op_stats)
        merged_st = merge_table_statuses(st_stats)
        merged_pay = merge_payment_statuses(pay_stats)
        upcoming_list = [result[i].get("upcoming_reservation") for i in indices]
        merged_up = next((u for u in upcoming_list if u), None)
        any_active = any(result[i].get("is_active") for i in indices)
        active_oid = next(
            (result[i].get("active_order_id") for i in indices if result[i].get("active_order_id")),
            None,
        )
        for i in indices:
            result[i]["operational_status"] = merged_op
            result[i]["status"] = merged_st
            result[i]["payment_status"] = merged_pay
            result[i]["is_active"] = any_active
            if active_oid is not None:
                result[i]["active_order_id"] = active_oid
            if merged_up is not None:
                result[i]["upcoming_reservation"] = merged_up
            elif merged_st != "reserved":
                result[i].pop("upcoming_reservation", None)

    return result

@router.post("")
@admin_user_limit()
def create_table(
    request: Request,
    table_data: models.TableCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    if table_data.floor_id is not None:
        require_tenant_floor(session, table_data.floor_id, current_user.tenant_id)
    table = models.Table(
        name=table_data.name,
        tenant_id=current_user.tenant_id,
        floor_id=table_data.floor_id,
    )
    session.add(table)
    session.commit()
    session.refresh(table)
    from . import platform_activation as platform_activation_svc

    platform_activation_svc.claim_activation_event_best_effort(
        current_user.tenant_id, platform_activation_svc.EVENT_FIRST_TABLE
    )
    # Return JSONResponse so slowapi can inject rate-limit headers (it requires a Response instance)
    return JSONResponse(
        content=table.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
    )

@router.put("/{table_id}")
@admin_user_limit()
def update_table(
    request: Request,
    table_id: int,
    table_update: models.TableUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Update table properties including canvas layout."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    # Update all provided fields
    if table_update.name is not None:
        table.name = table_update.name
    if table_update.floor_id is not None and table.table_group_id:
        raise HTTPException(
            status_code=400,
            detail="Unjoin the table group before moving this table to another floor",
        )
    if table_update.floor_id is not None:
        require_tenant_floor(session, table_update.floor_id, current_user.tenant_id)
        table.floor_id = table_update.floor_id
    if table_update.x_position is not None:
        table.x_position = table_update.x_position
    if table_update.y_position is not None:
        table.y_position = table_update.y_position
    if table_update.rotation is not None:
        table.rotation = table_update.rotation
    if table_update.shape is not None:
        table.shape = table_update.shape
    if table_update.width is not None:
        table.width = table_update.width
    if table_update.height is not None:
        table.height = table_update.height
    if table_update.seat_count is not None:
        table.seat_count = table_update.seat_count

    session.add(table)
    session.commit()
    session.refresh(table)
    # Return JSONResponse so slowapi can inject rate-limit headers (it requires a Response instance)
    return JSONResponse(
        content=table.model_dump(mode="json"),
        status_code=status.HTTP_200_OK,
    )

@router.post("/{table_id}/combine-open-orders")
@admin_user_limit()
def combine_table_open_orders(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_MARK_PAID))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """
    Merge unpaid open table orders for this table (and joined group members) into one order.

    Moves line items onto a target order, soft-deletes the others, and points active_order_id
    at the target. Does not transfer money: staff then mark the combined order paid once and
    print one pre-cuenta / Factura. Refuses orders with payment legs or fiscal invoices.
    """
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    member_ids = group_member_table_ids(session, current_user.tenant_id, table)
    if not member_ids:
        member_ids = [table_id]

    open_orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == current_user.tenant_id,
            models.Order.table_id.in_(member_ids),
            models.Order.deleted_at.is_(None),
            models.Order.paid_at.is_(None),
            models.Order.status != models.OrderStatus.cancelled,
            models.Order.order_channel == models.OrderChannel.table,
        )
    ).all()
    if len(open_orders) < 2:
        raise HTTPException(
            status_code=400,
            detail="Need at least two unpaid open orders on this table or joined group to combine",
        )

    for o in open_orders:
        assert_order_fiscally_mutable(session, current_user.tenant_id, o.id)
        if order_pay_svc.list_active_payments(session, o.id):
            raise HTTPException(
                status_code=400,
                detail=f"Order #{o.id} already has payments; finish or void them before combining",
            )

    def _combine_target_key(o: models.Order) -> tuple[int, int]:
        # Prefer live kitchen/service tickets over old "completed but unpaid" rows,
        # then the newest id. Avoid absorbing fresh tickets into a July zombie bill.
        completed_penalty = 1 if o.status == models.OrderStatus.completed else 0
        return (completed_penalty, -(o.id or 0))

    target: models.Order | None = None
    if table.active_order_id:
        target = next((o for o in open_orders if o.id == table.active_order_id), None)
    if target is None:
        target = sorted(open_orders, key=_combine_target_key)[0]
    sources = [o for o in open_orders if o.id != target.id]
    source_ids = [o.id for o in sources if o.id is not None]

    names: list[str] = []
    for o in [target, *sources]:
        n = (o.customer_name or "").strip()
        if n and n not in names:
            names.append(n)
    tip_extra = sum(int(o.tip_amount_cents or 0) for o in sources)
    note_bits = [f"Combined from orders {', '.join(f'#{i}' for i in source_ids)}"]
    if (target.notes or "").strip():
        note_bits.insert(0, target.notes.strip())

    for src in sources:
        items = session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == src.id)
        ).all()
        for it in items:
            it.order_id = target.id
            session.add(it)
        src.deleted_at = datetime.now(timezone.utc)
        src.deleted_by_user_id = current_user.id
        prev_table_id = src.table_id
        src.table_id = None
        session.add(src)
        order_audit_svc.record_order_change(
            session,
            tenant_id=current_user.tenant_id,
            order_id=src.id,
            actor_user_id=current_user.id,
            action=order_audit_svc.ACTION_SOFT_DELETE,
            summary=f"Soft-deleted after combine into order #{target.id}",
            payload={
                "combined_into_order_id": target.id,
                "previous_table_id": prev_table_id,
            },
        )

    order_audit_svc.record_order_change(
        session,
        tenant_id=current_user.tenant_id,
        order_id=target.id,
        actor_user_id=current_user.id,
        action=order_audit_svc.ACTION_COMBINE_ORDERS,
        summary=f"Combined open table orders into #{target.id}",
        payload={"merged_from_order_ids": source_ids, "table_ids": member_ids},
    )

    if tip_extra:
        target.tip_amount_cents = int(target.tip_amount_cents or 0) + tip_extra
    if names:
        target.customer_name = " + ".join(names)[:200]
    target.notes = " | ".join(note_bits)[:2000]
    # Re-open a completed unpaid target when live tickets were merged into it.
    if target.status == models.OrderStatus.completed and any(
        o.status
        not in (models.OrderStatus.completed, models.OrderStatus.cancelled)
        for o in sources
    ):
        target.status = models.OrderStatus.ready
    session.add(target)

    for mid in member_ids:
        trow = session.get(models.Table, mid)
        if not trow or trow.tenant_id != current_user.tenant_id:
            continue
        if trow.active_order_id in source_ids or trow.active_order_id is None:
            trow.active_order_id = target.id
            session.add(trow)
    if table.active_order_id in source_ids or table.active_order_id is None:
        table.active_order_id = target.id
        session.add(table)

    session.commit()
    session.refresh(target)
    # JSONResponse so slowapi can inject rate-limit headers (plain dict → 500 after commit).
    return JSONResponse(
        content={
            "order_id": target.id,
            "merged_from_order_ids": source_ids,
            "table_ids": member_ids,
            "customer_name": target.customer_name,
        }
    )

@router.delete("/{table_id}")
@admin_user_limit()
def delete_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
    lang: str = Depends(get_requested_language),
    reassign_to_table_id: int | None = Query(None, description="Reassign orders and reservations to this table before deleting"),
) -> JSONResponse:
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail=api_error_payload("table_not_found", lang))

    has_orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == current_user.tenant_id,
            models.Order.table_id == table_id,
            models.Order.deleted_at.is_(None),
        )
    ).first() is not None

    if has_orders and not reassign_to_table_id:
        raise HTTPException(
            status_code=400,
            detail=api_error_payload("table_has_orders", lang),
        )

    if reassign_to_table_id is not None:
        if reassign_to_table_id == table_id:
            raise HTTPException(
                status_code=400,
                detail=api_error_payload("reassign_target_must_differ", lang),
            )
        target = session.exec(
            select(models.Table).where(
                models.Table.id == reassign_to_table_id,
                models.Table.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail=api_error_payload("reassign_target_not_found", lang),
            )
        # Reassign active orders only (soft-deleted are unlinked or have no table)
        orders_linked = session.exec(
            select(models.Order).where(
                models.Order.tenant_id == current_user.tenant_id,
                models.Order.table_id == table_id,
                models.Order.deleted_at.is_(None),
            )
        ).all()
        for order in orders_linked:
            order.table_id = reassign_to_table_id
            session.add(order)
        # Reassign reservations (optional link)
        reservations_linked = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == current_user.tenant_id,
                models.Reservation.table_id == table_id,
            )
        ).all()
        for res in reservations_linked:
            res.table_id = reassign_to_table_id
            res.updated_at = datetime.now(timezone.utc)
            session.add(res)
    else:
        # No orders: just unlink reservations (set to null) before delete
        reservations_linked = session.exec(
            select(models.Reservation).where(
                models.Reservation.tenant_id == current_user.tenant_id,
                models.Reservation.table_id == table_id,
            )
        ).all()
        for res in reservations_linked:
            res.table_id = None
            res.updated_at = datetime.now(timezone.utc)
            session.add(res)

    gid = table.table_group_id
    others_in_group: list[models.Table] = []
    if gid:
        others_in_group = list(
            session.exec(
                select(models.Table).where(
                    models.Table.tenant_id == current_user.tenant_id,
                    models.Table.table_group_id == gid,
                    models.Table.id != table_id,
                )
            ).all()
        )

    session.delete(table)

    if gid:
        grp = session.get(models.TableGroup, gid)
        if grp and grp.tenant_id == current_user.tenant_id:
            if len(others_in_group) == 0:
                session.delete(grp)
            elif len(others_in_group) == 1:
                lone = others_in_group[0]
                lone.table_group_id = None
                session.add(lone)
                session.delete(grp)

    session.commit()
    return JSONResponse(
        content={"status": "deleted", "id": table_id},
        status_code=status.HTTP_200_OK,
    )

@router.post("/{table_id}/activate")
@admin_user_limit()
def activate_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Activate a table for ordering.
    Generates a PIN; no order is created until the first item is added via the menu.
    """
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    # Generate a cryptographically random 4-digit PIN
    pin = str(secrets.randbelow(9000) + 1000)

    # Activate table only; order is created when customer adds first items via POST /menu/.../order
    table.order_pin = pin
    table.is_active = True
    table.active_order_id = None
    table.activated_at = datetime.now(timezone.utc)

    session.commit()
    session.refresh(table)

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "pin": pin,
        "is_active": True,
        "active_order_id": None,
        "activated_at": table.activated_at.isoformat() if table.activated_at else None,
    })

@router.post("/{table_id}/close")
@admin_user_limit()
def close_table(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    body: models.StrictMustPayOverrideBody | None = Body(default=None),
) -> dict:
    """
    Close a table session.
    Clears the PIN and deactivates the table. Deletes the active order if it has no items.
    Finishes any seated reservation on this table so floor status matches staff closing the session.
    When strict must-pay-to-close is on, unpaid billable active orders block close (#465).
    """
    from app.main import (
        _mark_reservation_finished,
        _reservation_to_dict,
        _schedule_post_visit_thank_you,
        get_redis,
        publish_order_update,
        publish_reservation_update,
    )

    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    override_pw = body.override_password if body else None

    # If there is an active order with no (active) items, delete it so we don't keep empty orders
    if table.active_order_id:
        order = session.get(models.Order, table.active_order_id)
        if order:
            all_items = session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == order.id)
            ).all()
            active_count = sum(
                1 for it in all_items
                if not it.removed_by_customer and it.removed_by_user_id is None and it.status != models.OrderItemStatus.cancelled
            )
            if active_count == 0:
                for it in all_items:
                    session.delete(it)
                session.delete(order)
            else:
                tenant = session.get(models.Tenant, current_user.tenant_id)
                strict_must_pay_svc.enforce_or_override(
                    session=session,
                    tenant=tenant,
                    current_user=current_user,
                    order=order,
                    override_password=override_pw,
                    action="table_close",
                )

    # Clear session data
    table.order_pin = None
    table.is_active = False
    table.active_order_id = None

    seated_at_table = session.exec(
        select(models.Reservation).where(
            models.Reservation.tenant_id == current_user.tenant_id,
            models.Reservation.table_id == table_id,
            models.Reservation.status == models.ReservationStatus.seated,
        )
    ).all()
    finished_reservation_ids: list[int] = []
    for res in seated_at_table:
        _mark_reservation_finished(res)
        session.add(res)
        if res.id is not None:
            finished_reservation_ids.append(res.id)

    session.commit()
    session.refresh(table)

    for rid in finished_reservation_ids:
        r = session.get(models.Reservation, rid)
        if r:
            out = _reservation_to_dict(r, session, include_client_tech=True)
            publish_reservation_update(
                current_user.tenant_id, {"type": "reservation_finished", "reservation": out}
            )
            _schedule_post_visit_thank_you(background_tasks, current_user.tenant_id, rid)

    # Drop ephemeral shared draft cart for this table
    table_cart_svc.clear_cart(get_redis(), table_id)

    # Notify connected customers via WebSocket that the table has been closed
    publish_order_update(
        tenant_id=current_user.tenant_id,
        order_data={"type": "table_closed", "table_id": table_id},
        table_id=table_id,
    )

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "is_active": False,
        "message": "Table closed successfully",
    })

@router.post("/{table_id}/regenerate-pin")
@admin_user_limit()
def regenerate_table_pin(
    request: Request,
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_ACTIVATE))],
    session: Session = Depends(get_session),
) -> dict:
    """
    Generate a new PIN for an active table without closing it.
    Useful when staff suspects PIN has been shared.
    """
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    if not table.is_active:
        raise HTTPException(status_code=400, detail="Table is not active. Activate it first.")

    # Generate a cryptographically random 4-digit PIN
    pin = str(secrets.randbelow(9000) + 1000)
    table.order_pin = pin

    session.commit()
    session.refresh(table)

    return JSONResponse(content={
        "id": table.id,
        "name": table.name,
        "pin": pin,
        "is_active": True,
    })

@router.put("/{table_id}/assign-waiter")
@admin_user_limit()
def assign_waiter_to_table(
    request: Request,
    table_id: int,
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Assign a waiter to a specific table. Send waiter_id=null to unassign."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")

    waiter_id = body.get("waiter_id")
    if waiter_id is not None:
        waiter = session.exec(
            select(models.User).where(
                models.User.id == waiter_id,
                models.User.tenant_id == current_user.tenant_id,
                models.User.role == models.UserRole.waiter,
            )
        ).first()
        if not waiter:
            raise HTTPException(status_code=400, detail="Waiter not found or not a waiter role")
        table.assigned_waiter_id = waiter.id
    else:
        table.assigned_waiter_id = None

    session.add(table)
    session.commit()
    session.refresh(table)

    # Resolve waiter name for response
    waiter_name = None
    if table.assigned_waiter_id:
        w = get_tenant_user(session, table.assigned_waiter_id, current_user.tenant_id)
        waiter_name = w.full_name or w.email if w else None

    return JSONResponse(content={
        "table_id": table.id,
        "assigned_waiter_id": table.assigned_waiter_id,
        "assigned_waiter_name": waiter_name,
    })

@router.get("/{table_id}/staff-menu-token")
def get_staff_menu_token(
    table_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.ORDER_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Return a short-lived token for opening the public menu for this table without PIN (staff link)."""
    table = session.exec(
        select(models.Table).where(
            models.Table.id == table_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    from app.main import STAFF_MENU_TOKEN_EXPIRY, _sign_staff_menu_token

    token = _sign_staff_menu_token(table.token, current_user.id)
    display = (current_user.full_name or "").strip() or (current_user.email or "").strip() or None
    return {
        "token": token,
        "table_token": table.token,
        "expires_in": STAFF_MENU_TOKEN_EXPIRY,
        "staff_display_name": display,
        "staff_user_id": current_user.id,
    }


@groups_router.post("")
@admin_user_limit()
def create_table_group(
    request: Request,
    body: models.TableGroupCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """
    Join N tables into one logical group (same floor).

    Creates a new group from ungrouped tables, or expands one existing group by adding
    free (ungrouped) tables. By default allows one live party across the resulting set.
    With allow_multiple_occupied=true (staff confirm), multiple live parties may share one
    seating group; open orders stay on each table (not transferred or merged). Blocks
    merging two existing groups, or any table with a booked reservation.
    """
    ids = sorted({int(x) for x in body.table_ids})
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="At least two tables are required")
    tables = session.exec(
        select(models.Table).where(
            models.Table.id.in_(ids),
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).all()
    if len(tables) != len(ids):
        raise HTTPException(status_code=404, detail="One or more tables not found")
    floor_ids = {t.floor_id for t in tables}
    if len(floor_ids) != 1:
        raise HTTPException(status_code=400, detail="Tables must be on the same floor to join")

    existing_group_ids = {t.table_group_id for t in tables if t.table_group_id}
    if len(existing_group_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="Cannot merge two table groups; unjoin one first",
        )

    to_add = [t for t in tables if not t.table_group_id]
    expand_gid = next(iter(existing_group_ids)) if existing_group_ids else None
    if expand_gid is not None:
        if not to_add:
            raise HTTPException(
                status_code=400,
                detail="Selected tables are already in the same group",
            )
        result_members = list(tables_in_group(session, current_user.tenant_id, expand_gid)) + to_add
    else:
        to_add = list(tables)
        result_members = list(tables)

    busy_names: list[str] = []
    for t in result_members:
        if t.id is not None and table_has_reservation_status(
            session, t.id, models.ReservationStatus.booked
        ):
            raise HTTPException(
                status_code=400,
                detail="Resolve booked reservations on all selected tables before joining",
            )
        if table_has_live_party(session, t):
            busy_names.append((t.name or "").strip() or f"#{t.id}")

    if len(busy_names) > 1 and not body.allow_multiple_occupied:
        raise HTTPException(
            status_code=400,
            detail=(
                "Cannot join two occupied tables. Keep one live party and join free tables "
                f"onto it, or confirm Join anyway (orders stay per table; busy: "
                f"{', '.join(busy_names)})."
            ),
        )

    if expand_gid is not None:
        g_id = expand_gid
    else:
        g = models.TableGroup(tenant_id=current_user.tenant_id)
        session.add(g)
        session.commit()
        session.refresh(g)
        g_id = g.id

    for t in to_add:
        t.table_group_id = g_id
        session.add(t)
    member_ids = sorted(
        {
            m.id
            for m in tables_in_group(session, current_user.tenant_id, g_id)
            if m.id is not None
        }
    )
    names = [
        ((m.name or "").strip() or f"#{m.id}")
        for m in tables_in_group(session, current_user.tenant_id, g_id)
    ]
    join_kind = "expand" if expand_gid is not None else "create"
    if len(busy_names) > 1 and body.allow_multiple_occupied:
        join_kind = "join_anyway"
    tenant_activity_svc.record_activity(
        session,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action=tenant_activity_svc.ACTION_TABLE_JOIN,
        summary=f"Joined tables ({join_kind}): {', '.join(names)}",
        payload={
            "group_id": g_id,
            "table_ids": member_ids,
            "table_names": names,
            "join_kind": join_kind,
            "allow_multiple_occupied": bool(body.allow_multiple_occupied),
            "busy_tables": busy_names,
        },
    )
    session.commit()
    # JSONResponse so slowapi can inject rate-limit headers (requires a Response instance)
    return JSONResponse(
        content={
            "id": g_id,
            "table_ids": member_ids,
            "tenant_id": current_user.tenant_id,
        },
        status_code=status.HTTP_201_CREATED,
    )

@groups_router.delete("/{group_id}")
@admin_user_limit()
def delete_table_group(
    request: Request,
    group_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Dissolve a table group; physical tables and tokens are unchanged."""
    g = session.exec(
        select(models.TableGroup).where(
            models.TableGroup.id == group_id,
            models.TableGroup.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not g:
        raise HTTPException(status_code=404, detail="Table group not found")
    members = tables_in_group(session, current_user.tenant_id, group_id)
    member_ids = [m.id for m in members if m.id is not None]
    names = [((m.name or "").strip() or f"#{m.id}") for m in members]
    for t in members:
        t.table_group_id = None
        session.add(t)
    session.delete(g)
    tenant_activity_svc.record_activity(
        session,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action=tenant_activity_svc.ACTION_TABLE_UNJOIN,
        summary=f"Unjoined tables: {', '.join(names)}",
        payload={
            "group_id": group_id,
            "table_ids": member_ids,
            "table_names": names,
        },
    )
    session.commit()
    return JSONResponse(
        content={"dissolved": True, "id": group_id, "table_ids": member_ids},
        status_code=status.HTTP_200_OK,
    )
