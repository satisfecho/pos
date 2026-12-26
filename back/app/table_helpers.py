"""Shared table / table-group helpers (#633 / docs/0124 slice 10).

Used by ``table_routes`` and reservation capacity logic still in ``main``.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlmodel import Session, select

from . import models


def get_tenant_floor(
    session: Session, floor_id: int | None, tenant_id: int | None
) -> models.Floor | None:
    """Load a floor only when it exists and belongs to ``tenant_id`` (#677)."""
    if floor_id is None or tenant_id is None:
        return None
    floor = session.get(models.Floor, floor_id)
    if floor is None or floor.tenant_id != tenant_id:
        return None
    return floor


def require_tenant_floor(
    session: Session, floor_id: int, tenant_id: int | None
) -> models.Floor:
    """Reject a missing or foreign floor on table writes (#677)."""
    floor = get_tenant_floor(session, floor_id, tenant_id)
    if floor is None:
        raise HTTPException(status_code=404, detail="Floor not found")
    return floor


def get_tenant_user(
    session: Session, user_id: int | None, tenant_id: int | None
) -> models.User | None:
    """Load a user only when it exists and belongs to ``tenant_id`` (#677)."""
    if user_id is None or tenant_id is None:
        return None
    user = session.get(models.User, user_id)
    if user is None or user.tenant_id != tenant_id:
        return None
    return user


def resolve_table_effective_waiter(
    session: Session, table: models.Table | None
) -> tuple[int | None, str | None]:
    """Table assigned waiter, else same-tenant floor default waiter (#677)."""
    if table is None:
        return None, None
    effective_id = table.assigned_waiter_id
    if not effective_id and table.floor_id:
        floor = get_tenant_floor(session, table.floor_id, table.tenant_id)
        if floor:
            effective_id = floor.default_waiter_id
    name = None
    if effective_id:
        waiter = get_tenant_user(session, effective_id, table.tenant_id)
        if waiter:
            name = waiter.full_name or waiter.email
        else:
            effective_id = None
    return effective_id, name


def table_has_open_kitchen_order(session: Session, table_id: int | None) -> bool:
    if table_id is None:
        return False
    return (
        session.exec(
            select(models.Order).where(
                models.Order.table_id == table_id,
                models.Order.deleted_at.is_(None),
                models.Order.status.in_(
                    [
                        models.OrderStatus.pending,
                        models.OrderStatus.preparing,
                        models.OrderStatus.ready,
                        models.OrderStatus.partially_delivered,
                    ]
                ),
            )
        ).first()
        is not None
    )


def table_has_reservation_status(
    session: Session, table_id: int | None, status: models.ReservationStatus
) -> bool:
    if table_id is None:
        return False
    return (
        session.exec(
            select(models.Reservation).where(
                models.Reservation.table_id == table_id,
                models.Reservation.status == status,
            )
        ).first()
        is not None
    )


def table_has_live_party(session: Session, table: models.Table) -> bool:
    """True when the table already hosts a party (session, open order, or seated reservation)."""
    if table.is_active:
        return True
    if table_has_open_kitchen_order(session, table.id):
        return True
    if table_has_reservation_status(session, table.id, models.ReservationStatus.seated):
        return True
    return False


def tables_in_group(
    session: Session, tenant_id: int, group_id: int
) -> list[models.Table]:
    return list(
        session.exec(
            select(models.Table).where(
                models.Table.tenant_id == tenant_id,
                models.Table.table_group_id == group_id,
            )
        ).all()
    )


def group_total_seats(session: Session, tenant_id: int, table: models.Table) -> int:
    if not table.table_group_id:
        return table.seat_count
    members = tables_in_group(session, tenant_id, table.table_group_id)
    return sum(m.seat_count for m in members)


def group_member_table_ids(session: Session, tenant_id: int, table: models.Table) -> list[int]:
    if not table.table_group_id:
        return [table.id] if table.id is not None else []
    return sorted(
        tid
        for tid in (
            m.id for m in tables_in_group(session, tenant_id, table.table_group_id)
        )
        if tid is not None
    )


def table_group_display_label(session: Session, tenant_id: int, table: models.Table) -> str | None:
    if not table.table_group_id:
        return None
    members = tables_in_group(session, tenant_id, table.table_group_id)
    names = sorted((m.name or "") for m in members)
    return " + ".join(names) if names else None


def append_table_group_fields(
    session: Session,
    tenant_id: int,
    table: models.Table,
    row: dict,
) -> None:
    """Mutates row with group_member_ids, group_seat_total, table_group_id."""
    row["table_group_id"] = table.table_group_id
    if not table.table_group_id or table.id is None:
        row["group_member_ids"] = None
        row["group_seat_total"] = None
        return
    members = tables_in_group(session, tenant_id, table.table_group_id)
    ids = sorted(m.id for m in members if m.id is not None)
    row["group_member_ids"] = ids
    row["group_seat_total"] = sum(m.seat_count for m in members)


_OP_STATUS_RANK = {
    "available": 1,
    "reserved": 2,
    "occupied": 3,
    "open_order": 4,
    "ready_to_serve": 5,
}


def merge_payment_statuses(statuses: list[str]) -> str:
    if any(s == "pending" for s in statuses):
        return "pending"
    if any(s == "paid" for s in statuses):
        return "paid"
    return "none"


def merge_operational_statuses(statuses: list[str]) -> str:
    best = "available"
    best_r = 0
    for s in statuses:
        r = _OP_STATUS_RANK.get(s, 0)
        if r > best_r:
            best_r = r
            best = s
    return best


def merge_table_statuses(statuses: list[str]) -> str:
    if any(s == "occupied" for s in statuses):
        return "occupied"
    if any(s == "reserved" for s in statuses):
        return "reserved"
    return "available"
