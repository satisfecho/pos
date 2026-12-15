"""Staff floors CRUD (#629 / docs/0124 slice 7).

Paths stay under ``/floors``. Permission-gated via ``FLOOR_READ`` /
``FLOOR_WRITE`` / ``TABLE_WRITE`` (assign-waiter). Behaviour matches the
previous handlers in ``main.py``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from . import models
from .db import get_session
from .permissions import Permission, require_permission

router = APIRouter()

_FLOOR_DECORATION_KINDS = frozenset({"wall", "plant"})
_FLOOR_DECORATIONS_MAX = 80


def _parse_floor_seating_zone_for_write(raw: str | None) -> str:
    """Validate API input for Floor.seating_zone (indoor | outdoor | any)."""
    if raw is None or not str(raw).strip():
        return "any"
    s = str(raw).strip().lower()
    if s in ("indoor", "outdoor", "any"):
        return s
    raise HTTPException(status_code=400, detail="Invalid seating_zone")


def _normalize_floor_decorations_for_write(raw: list | None) -> list[dict]:
    """Validate and normalize Floor.decorations JSON (#524). Visual-only décor (not seats/orders)."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise HTTPException(status_code=400, detail="decorations must be a list")
    if len(raw) > _FLOOR_DECORATIONS_MAX:
        raise HTTPException(
            status_code=400,
            detail=f"decorations: at most {_FLOOR_DECORATIONS_MAX} items",
        )
    out: list[dict] = []
    seen_ids: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail=f"decorations[{i}] must be an object")
        kind = str(item.get("kind") or "").strip().lower()
        if kind not in _FLOOR_DECORATION_KINDS:
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}].kind must be wall or plant",
            )
        did = str(item.get("id") or "").strip()
        if not did or len(did) > 64:
            raise HTTPException(status_code=400, detail=f"decorations[{i}].id is required (max 64)")
        if did in seen_ids:
            raise HTTPException(status_code=400, detail=f"decorations[{i}].id is duplicated")
        seen_ids.add(did)
        try:
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            width = float(item.get("width", 40))
            height = float(item.get("height", 40))
            rotation = float(item.get("rotation", 0))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}] x/y/width/height/rotation must be numbers",
            )
        if width < 4 or width > 800 or height < 4 or height > 800:
            raise HTTPException(
                status_code=400,
                detail=f"decorations[{i}] width/height must be between 4 and 800",
            )
        # Keep positions on a generous canvas; client clamps further.
        if abs(x) > 5000 or abs(y) > 5000:
            raise HTTPException(status_code=400, detail=f"decorations[{i}] x/y out of range")
        # Normalize rotation to [-360, 360]
        if abs(rotation) > 360:
            rotation = ((rotation + 180) % 360) - 180
        out.append(
            {
                "id": did,
                "kind": kind,
                "x": round(x, 2),
                "y": round(y, 2),
                "width": round(width, 2),
                "height": round(height, 2),
                "rotation": round(rotation, 2),
            }
        )
    return out


@router.get("")
def list_floors(
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_READ))],
    session: Session = Depends(get_session),
) -> list[dict]:
    """List all floors for this tenant, including default waiter info."""
    floors = session.exec(
        select(models.Floor)
        .where(models.Floor.tenant_id == current_user.tenant_id)
        .order_by(models.Floor.sort_order, models.Floor.name)
    ).all()

    # Collect waiter IDs to resolve names in one query
    waiter_ids = {f.default_waiter_id for f in floors if f.default_waiter_id}
    waiter_map: dict[int, str] = {}
    if waiter_ids:
        waiters = session.exec(
            select(models.User).where(models.User.id.in_(waiter_ids))
        ).all()
        waiter_map = {w.id: (w.full_name or w.email) for w in waiters}

    result = []
    for f in floors:
        d = f.model_dump()
        d["default_waiter_name"] = waiter_map.get(f.default_waiter_id) if f.default_waiter_id else None
        result.append(d)
    return result


@router.post("")
def create_floor(
    floor_data: models.FloorCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> models.Floor:
    """Create a new floor/zone."""
    # Auto-assign sort_order if not provided
    sort_order = floor_data.sort_order
    if sort_order is None:
        max_order = session.exec(
            select(models.Floor.sort_order)
            .where(models.Floor.tenant_id == current_user.tenant_id)
            .order_by(models.Floor.sort_order.desc())
        ).first()
        sort_order = (max_order or 0) + 1

    sz = (
        _parse_floor_seating_zone_for_write(floor_data.seating_zone)
        if floor_data.seating_zone is not None
        else "any"
    )
    surcharge_pct = 0
    if floor_data.surcharge_percent is not None:
        try:
            surcharge_pct = int(floor_data.surcharge_percent)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="surcharge_percent must be an integer 0-100")
        if surcharge_pct < 0 or surcharge_pct > 100:
            raise HTTPException(status_code=400, detail="surcharge_percent must be 0-100")
    decorations = (
        _normalize_floor_decorations_for_write(floor_data.decorations)
        if floor_data.decorations is not None
        else []
    )
    floor = models.Floor(
        name=floor_data.name,
        sort_order=sort_order,
        tenant_id=current_user.tenant_id,
        is_active=floor_data.is_active if floor_data.is_active is not None else True,
        seating_zone=sz,
        surcharge_percent=surcharge_pct,
        decorations=decorations,
    )
    session.add(floor)
    session.commit()
    session.refresh(floor)
    return floor


@router.put("/{floor_id}")
def update_floor(
    floor_id: int,
    floor_update: models.FloorUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> models.Floor:
    """Update a floor."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    if floor_update.name is not None:
        floor.name = floor_update.name
    if floor_update.sort_order is not None:
        floor.sort_order = floor_update.sort_order
    if floor_update.default_waiter_id is not None:
        if floor_update.default_waiter_id == 0:
            floor.default_waiter_id = None
        else:
            waiter = session.exec(
                select(models.User).where(
                    models.User.id == floor_update.default_waiter_id,
                    models.User.tenant_id == current_user.tenant_id,
                    models.User.role == models.UserRole.waiter,
                )
            ).first()
            if not waiter:
                raise HTTPException(status_code=400, detail="Waiter not found")
            floor.default_waiter_id = waiter.id
    if floor_update.is_active is not None:
        floor.is_active = floor_update.is_active
    if floor_update.seating_zone is not None:
        floor.seating_zone = _parse_floor_seating_zone_for_write(floor_update.seating_zone)
    if floor_update.surcharge_percent is not None:
        try:
            surcharge_pct = int(floor_update.surcharge_percent)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="surcharge_percent must be an integer 0-100")
        if surcharge_pct < 0 or surcharge_pct > 100:
            raise HTTPException(status_code=400, detail="surcharge_percent must be 0-100")
        floor.surcharge_percent = surcharge_pct
    if floor_update.decorations is not None:
        floor.decorations = _normalize_floor_decorations_for_write(floor_update.decorations)

    session.add(floor)
    session.commit()
    session.refresh(floor)
    return floor


@router.delete("/{floor_id}")
def delete_floor(
    floor_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.FLOOR_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a floor. Tables on this floor will have floor_id set to null."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()

    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

    # Explicit unlink: some DBs still have table_floor_id_fkey without ON DELETE SET NULL
    # (ADD COLUMN IF NOT EXISTS skipped the cascade when the column already existed).
    tables_on_floor = session.exec(
        select(models.Table).where(
            models.Table.floor_id == floor_id,
            models.Table.tenant_id == current_user.tenant_id,
        )
    ).all()
    for table in tables_on_floor:
        table.floor_id = None
        session.add(table)

    session.delete(floor)
    session.commit()
    return {"status": "deleted", "id": floor_id}


@router.put("/{floor_id}/assign-waiter")
def assign_waiter_to_floor(
    floor_id: int,
    body: dict,
    current_user: Annotated[models.User, Depends(require_permission(Permission.TABLE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Assign a default waiter to a floor. Send waiter_id=null to unassign."""
    floor = session.exec(
        select(models.Floor).where(
            models.Floor.id == floor_id,
            models.Floor.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not floor:
        raise HTTPException(status_code=404, detail="Floor not found")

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
        floor.default_waiter_id = waiter.id
    else:
        floor.default_waiter_id = None

    session.add(floor)
    session.commit()
    session.refresh(floor)

    # Resolve waiter name for response
    waiter_name = None
    if floor.default_waiter_id:
        w = session.get(models.User, floor.default_waiter_id)
        waiter_name = w.full_name or w.email if w else None

    return {
        "floor_id": floor.id,
        "default_waiter_id": floor.default_waiter_id,
        "default_waiter_name": waiter_name,
    }
