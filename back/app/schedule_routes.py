"""Staff working plan / schedule HTTP (#630 / docs/0124 slice 8).

Paths stay under ``/schedule``. Permission-gated via ``SCHEDULE_READ`` /
``SCHEDULE_WRITE`` (notification uses authenticated user). Behaviour matches
the previous handlers in ``main.py``.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from . import models, security
from .db import get_session
from .permissions import Permission, can_manage_all_schedules, require_permission
from .schedule_export_i18n import planned_vs_export_labels, schedule_export_labels
from .work_session_serialization import work_session_net_duration_minutes

router = APIRouter()


def _shift_to_dict(shift: models.Shift, user_name: str, user_role: str) -> dict:
    """Build shift response with user name and role."""
    return {
        "id": shift.id,
        "tenant_id": shift.tenant_id,
        "user_id": shift.user_id,
        "user_name": user_name,
        "user_role": user_role,
        "date": shift.shift_date.isoformat() if shift.shift_date else None,
        "start_time": shift.start_time.strftime("%H:%M") if shift.start_time else None,
        "end_time": shift.end_time.strftime("%H:%M") if shift.end_time else None,
        "label": shift.label,
        "created_at": shift.created_at.isoformat() if shift.created_at else None,
        "updated_at": shift.updated_at.isoformat() if shift.updated_at else None,
    }


def _mark_working_plan_updated(session: Session, tenant_id: int) -> None:
    """Set tenant.working_plan_updated_at so owner sees the '*' in nav."""
    tenant = session.get(models.Tenant, tenant_id)
    if tenant:
        tenant.working_plan_updated_at = datetime.now(timezone.utc)
        session.add(tenant)


def _mark_working_plan_seen_by_owner(session: Session, tenant_id: int) -> None:
    """Set tenant.working_plan_owner_seen_at when owner views the working plan."""
    tenant = session.get(models.Tenant, tenant_id)
    if tenant:
        tenant.working_plan_owner_seen_at = datetime.now(timezone.utc)
        session.add(tenant)


@router.get("/notification")
def schedule_notification(
    current_user: Annotated[models.User, Depends(security.get_current_user)],
    session: Session = Depends(get_session),
) -> dict:
    """Return whether the owner has unseen working plan updates (for '*' in nav). Only owners get has_updates."""
    if current_user.tenant_id is None or current_user.role != models.UserRole.owner:
        return {"has_updates": False}
    tenant = session.get(models.Tenant, current_user.tenant_id)
    if not tenant or not tenant.working_plan_updated_at:
        return {"has_updates": False}
    if not tenant.working_plan_owner_seen_at:
        return {"has_updates": True}
    return {"has_updates": tenant.working_plan_updated_at > tenant.working_plan_owner_seen_at}


@router.get("")
def list_schedule(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD"),
) -> list[dict]:
    """List shifts for the tenant in the given date range (inclusive)."""
    from datetime import datetime as dt_parse
    try:
        fd = dt_parse.strptime(from_date, "%Y-%m-%d").date()
        td = dt_parse.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    user_ids = {s.user_id for s in shifts}
    user_map: dict[int, tuple[str, str]] = {}
    if user_ids:
        users = session.exec(
            select(models.User).where(models.User.id.in_(user_ids))
        ).all()
        for u in users:
            user_map[u.id] = (u.full_name or u.email or "", u.role.value if u.role else "")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()
    return [_shift_to_dict(s, user_map.get(s.user_id, ("", ""))[0], user_map.get(s.user_id, ("", ""))[1]) for s in shifts]


_SCHEDULE_PLAN_USER_ROLES = frozenset(
    {
        models.UserRole.owner,
        models.UserRole.admin,
        models.UserRole.kitchen,
        models.UserRole.bartender,
        models.UserRole.waiter,
        models.UserRole.receptionist,
    }
)


def _require_schedule_shift_access(actor: models.User, shift_user_id: int) -> None:
    """Non-owner/admin callers may only write shifts assigned to themselves."""
    if can_manage_all_schedules(actor):
        return
    if shift_user_id != actor.id:
        raise HTTPException(status_code=403, detail="Permission denied")


@router.get("/export")
def export_schedule_month(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    user_id: int = Query(..., description="Scheduled worker (must belong to tenant)"),
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    lang: str | None = Query(None, description="UI language for column headers (e.g. en, de, es)"),
) -> StreamingResponse:
    """Export one worker's shifts for a calendar month as Excel. Dates/times match the schedule API (tenant calendar day + local times)."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    target = session.exec(
        select(models.User).where(
            models.User.id == user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not target:
        raise HTTPException(status_code=400, detail="User not found")
    if target.role not in _SCHEDULE_PLAN_USER_ROLES:
        raise HTTPException(status_code=400, detail="User cannot be scheduled on the working plan")
    fd = date(year, month, 1)
    ld = date(year, month, monthrange(year, month)[1])
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.user_id == user_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= ld)
        .order_by(models.Shift.shift_date.asc(), models.Shift.start_time.asc())
    ).all()
    L = schedule_export_labels(lang)
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="Excel export requires openpyxl")
    wb = Workbook()
    ws = wb.active
    title_base = f"{L['sheet']} {year}-{month:02d}"
    ws.title = title_base[:31]
    worker_name = target.full_name or target.email or str(user_id)
    user_role = target.role.value if target.role else ""
    ws.append(
        [
            L["date"],
            L["start_time"],
            L["end_time"],
            L["label"],
            L["employee"],
            L["role"],
        ]
    )
    for s in shifts:
        ws.append(
            [
                s.shift_date.isoformat(),
                s.start_time.strftime("%H:%M") if s.start_time else "",
                s.end_time.strftime("%H:%M") if s.end_time else "",
                (s.label or ""),
                worker_name,
                user_role,
            ]
        )
    start_dt = datetime.combine(fd, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(ld, time.max, tzinfo=timezone.utc)
    tip_orders = session.exec(
        select(models.Order)
        .where(models.Order.tenant_id == current_user.tenant_id)
        .where(models.Order.tip_attributed_user_id == user_id)
        .where(models.Order.status == models.OrderStatus.paid)
        .where(models.Order.deleted_at.is_(None))
        .where(models.Order.paid_at >= start_dt)
        .where(models.Order.paid_at <= end_dt)
    ).all()
    tip_total = sum(int(o.tip_amount_cents or 0) for o in tip_orders)
    ws.append([])
    ws.append(
        [
            L["tips_month"],
            "",
            "",
            "",
            "",
            str(tip_total),
        ]
    )
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    fn = f"working-plan-{user_id}-{year}-{month:02d}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@router.get("/plan-users", response_model=list[models.UserResponse])
def list_schedule_plan_users(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
) -> list[models.UserResponse]:
    """Staff who may be assigned shifts (same role set as Excel export). Uses SCHEDULE_READ only so kitchen/bar/waiters can load the worker list without user:read."""
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    rows = session.exec(
        select(models.User).where(models.User.tenant_id == current_user.tenant_id)
    ).all()
    out: list[models.UserResponse] = []
    for u in rows:
        if u.role in _SCHEDULE_PLAN_USER_ROLES:
            out.append(
                models.UserResponse(
                    id=u.id,
                    email=u.email,
                    full_name=u.full_name,
                    role=u.role,
                    tenant_id=u.tenant_id,
                    provider_id=getattr(u, "provider_id", None),
                )
            )
    out.sort(key=lambda r: ((r.full_name or r.email or "").lower(), r.id))
    return out


def _shift_duration_minutes(start_t: time, end_t: time) -> int:
    sm = start_t.hour * 60 + start_t.minute
    em = end_t.hour * 60 + end_t.minute
    return max(0, em - sm)


def _format_hours_minutes_for_export(total_minutes: int) -> str:
    if total_minutes == 0:
        return "0"
    h, m = divmod(total_minutes, 60)
    if m:
        return f"{h}h {m}m"
    return f"{h}h"


def _format_hours_minutes_signed_for_export(total_minutes: int) -> str:
    if total_minutes == 0:
        return "0"
    sign = "+" if total_minutes > 0 else "−"
    return sign + _format_hours_minutes_for_export(abs(total_minutes))


def _schedule_planned_vs_actual_row_dicts(
    session: Session,
    tenant_id: int,
    fd: date,
    td: date,
    user_id_filter: int | None = None,
) -> list[dict]:
    """Planned shift minutes vs clocked net minutes per user per day (UTC day for actual)."""
    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    start_utc = datetime.combine(fd, time.min, tzinfo=timezone.utc)
    end_exclusive = datetime.combine(td + timedelta(days=1), time.min, tzinfo=timezone.utc)
    q = (
        select(models.WorkSession)
        .where(models.WorkSession.tenant_id == tenant_id)
        .where(models.WorkSession.started_at >= start_utc)
        .where(models.WorkSession.started_at < end_exclusive)
    )
    rows_ws = session.exec(q).all()

    planned: dict[tuple[int, date], int] = {}
    actual: dict[tuple[int, date], int] = {}
    user_ids: set[int] = set()

    for s in shifts:
        key = (s.user_id, s.shift_date)
        planned[key] = planned.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)
        user_ids.add(s.user_id)

    for ws in rows_ws:
        if ws.ended_at is None:
            continue
        nm = work_session_net_duration_minutes(ws, session)
        if nm is None:
            continue
        d = ws.started_at.date()
        key = (ws.user_id, d)
        actual[key] = actual.get(key, 0) + nm
        user_ids.add(ws.user_id)

    all_keys = set(planned.keys()) | set(actual.keys())
    names: dict[int, str] = {}
    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    out_rows: list[dict] = []
    for user_id, day in sorted(all_keys, key=lambda x: (x[1], x[0])):
        p = planned.get((user_id, day), 0)
        a = actual.get((user_id, day), 0)
        out_rows.append(
            {
                "user_id": user_id,
                "user_name": names.get(user_id, ""),
                "date": day.isoformat(),
                "planned_minutes": p,
                "actual_minutes": a,
                "variance_minutes": a - p,
            }
        )
    if user_id_filter is not None:
        out_rows = [r for r in out_rows if r["user_id"] == user_id_filter]
    return out_rows


def _week_start_monday(d: date) -> date:
    """Monday as first day of week (Python Monday=0)."""
    return d - timedelta(days=d.weekday())


@router.post("/copy-week")
def copy_schedule_week(
    body: models.ShiftWeekCopy,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Copy all planned shifts from one Mon–Sun week to another (e.g. repeat rota). Both week starts must be Mondays."""
    from datetime import datetime as dt_parse

    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    try:
        src = dt_parse.strptime(body.source_week_start, "%Y-%m-%d").date()
        tgt = dt_parse.strptime(body.target_week_start, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if src.weekday() != 0 or tgt.weekday() != 0:
        raise HTTPException(status_code=400, detail="source_week_start and target_week_start must be Mondays")
    if src == tgt:
        raise HTTPException(status_code=400, detail="Source and target week must differ")
    delta_days = (tgt - src).days
    src_end = src + timedelta(days=6)
    stmt = (
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= src)
        .where(models.Shift.shift_date <= src_end)
    )
    if not can_manage_all_schedules(current_user):
        stmt = stmt.where(models.Shift.user_id == current_user.id)
    shifts = session.exec(stmt).all()
    created_count = 0
    skipped_existing_count = 0
    for s in shifts:
        new_date = s.shift_date + timedelta(days=delta_days)
        if body.skip_days_with_existing_shift:
            existing = session.exec(
                select(models.Shift)
                .where(models.Shift.tenant_id == current_user.tenant_id)
                .where(models.Shift.user_id == s.user_id)
                .where(models.Shift.shift_date == new_date)
                .limit(1)
            ).first()
            if existing is not None:
                skipped_existing_count += 1
                continue
        new_shift = models.Shift(
            tenant_id=current_user.tenant_id,
            user_id=s.user_id,
            shift_date=new_date,
            start_time=s.start_time,
            end_time=s.end_time,
            label=s.label,
        )
        session.add(new_shift)
        created_count += 1
    if created_count:
        _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    return {"created_count": created_count, "skipped_existing_count": skipped_existing_count}


@router.get("/planned-vs-actual")
def schedule_planned_vs_actual(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    user_id: int | None = Query(None, description="If set, only this tenant user’s rows (same tenant)"),
) -> dict:
    """Compare planned shift minutes (working plan) to clocked net minutes (UTC day by started_at)."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if user_id is not None:
        target = session.exec(
            select(models.User).where(
                models.User.id == user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(status_code=400, detail="User not found")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    out_rows = _schedule_planned_vs_actual_row_dicts(session, current_user.tenant_id, fd, td, user_id)
    return {"rows": out_rows}


@router.get("/planned-vs-actual/export")
def export_schedule_planned_vs_actual(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    user_id: int | None = Query(None, description="If set, only this tenant user’s rows (same tenant)"),
    lang: str | None = Query(None, description="UI language for column headers (e.g. en, de, es)"),
) -> StreamingResponse:
    """Export planned vs clocked table for the date range as Excel (.xlsx); columns match the working-plan UI."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    target: models.User | None = None
    if user_id is not None:
        target = session.exec(
            select(models.User).where(
                models.User.id == user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not target:
            raise HTTPException(status_code=400, detail="User not found")

    raw_rows = _schedule_planned_vs_actual_row_dicts(session, current_user.tenant_id, fd, td, user_id)
    rows = [r for r in raw_rows if r["planned_minutes"] > 0 or r["actual_minutes"] > 0]

    L = planned_vs_export_labels(lang)
    totals_scope = L["scope_all"]
    if user_id is not None and target is not None:
        totals_scope = target.full_name or target.email or str(user_id)
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="Excel export requires openpyxl")

    wb = Workbook()
    ws = wb.active
    title = f"{L['sheet']} {from_date}_{to_date}"
    ws.title = title[:31]
    ws.append([L["date"], L["staff"], L["planned"], L["clocked"], L["variance"]])
    total_p = 0
    total_a = 0
    for r in rows:
        total_p += int(r["planned_minutes"])
        total_a += int(r["actual_minutes"])
        ws.append(
            [
                r["date"],
                r["user_name"],
                _format_hours_minutes_for_export(int(r["planned_minutes"])),
                _format_hours_minutes_for_export(int(r["actual_minutes"])),
                _format_hours_minutes_signed_for_export(int(r["variance_minutes"])),
            ]
        )
    ws.append([])
    ws.append(
        [
            L["totals"],
            totals_scope,
            _format_hours_minutes_for_export(total_p),
            _format_hours_minutes_for_export(total_a),
            _format_hours_minutes_signed_for_export(total_a - total_p),
        ]
    )

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    fn = f"planned-vs-clocked-{from_date}-to-{to_date}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@router.get("/compliance-summary")
def schedule_compliance_summary(
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
    from_date: str = Query(..., description="Start date YYYY-MM-DD"),
    to_date: str = Query(..., description="End date YYYY-MM-DD (inclusive)"),
    max_weekly_minutes: int = Query(
        2400,
        ge=60,
        le=10080,
        description="Flag weekly planned total above this (default 40h)",
    ),
    min_rest_minutes: int = Query(
        660,
        ge=0,
        le=1440,
        description="Minimum gap between end of one shift and start of next (default 11h)",
    ),
    yearly_warn_minutes: int = Query(
        108000,
        ge=60,
        description="Warn when yearly planned minutes exceed this (default 1800h)",
    ),
) -> dict:
    """Heuristic compliance checks on planned shifts: weekly load, rest between shifts, yearly threshold."""
    try:
        fd = datetime.strptime(from_date, "%Y-%m-%d").date()
        td = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if fd > td:
        raise HTTPException(status_code=400, detail="from_date must be <= to_date")
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    if current_user.role == models.UserRole.owner and current_user.tenant_id:
        _mark_working_plan_seen_by_owner(session, current_user.tenant_id)
        session.commit()

    shifts = session.exec(
        select(models.Shift)
        .where(models.Shift.tenant_id == current_user.tenant_id)
        .where(models.Shift.shift_date >= fd)
        .where(models.Shift.shift_date <= td)
    ).all()
    warnings: list[dict] = []

    # Weekly planned totals per user per ISO week (Monday start)
    weekly: dict[tuple[int, date], int] = {}
    for s in shifts:
        wk = _week_start_monday(s.shift_date)
        key = (s.user_id, wk)
        weekly[key] = weekly.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)

    user_ids = {s.user_id for s in shifts}
    names: dict[int, str] = {}
    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    for (uid, wk), minutes in weekly.items():
        if minutes > max_weekly_minutes:
            warnings.append(
                {
                    "code": "weekly_planned_over_limit",
                    "user_id": uid,
                    "user_name": names.get(uid, ""),
                    "week_start": wk.isoformat(),
                    "planned_minutes": minutes,
                    "limit_minutes": max_weekly_minutes,
                }
            )

    # Rest between consecutive shifts (per user, chronological)
    by_user: dict[int, list[models.Shift]] = {}
    for s in shifts:
        by_user.setdefault(s.user_id, []).append(s)
    for uid, lst in by_user.items():
        lst.sort(key=lambda x: (x.shift_date, x.start_time))
        for i in range(len(lst) - 1):
            a, b = lst[i], lst[i + 1]
            end_a = datetime.combine(a.shift_date, a.end_time)
            start_b = datetime.combine(b.shift_date, b.start_time)
            gap_min = (start_b - end_a).total_seconds() / 60.0
            if gap_min >= 0 and gap_min < min_rest_minutes:
                warnings.append(
                    {
                        "code": "rest_between_shifts",
                        "user_id": uid,
                        "user_name": names.get(uid, ""),
                        "after_shift_id": a.id,
                        "before_shift_id": b.id,
                        "gap_minutes": int(gap_min),
                        "required_min_rest_minutes": min_rest_minutes,
                    }
                )

    # Calendar-year planned totals (full year per calendar year overlapping the query range)
    years = list(range(fd.year, td.year + 1))
    yearly: dict[tuple[int, int], int] = {}
    for y in years:
        y_shifts = session.exec(
            select(models.Shift)
            .where(models.Shift.tenant_id == current_user.tenant_id)
            .where(models.Shift.shift_date >= date(y, 1, 1))
            .where(models.Shift.shift_date <= date(y, 12, 31))
        ).all()
        for s in y_shifts:
            key = (s.user_id, y)
            yearly[key] = yearly.get(key, 0) + _shift_duration_minutes(s.start_time, s.end_time)
            user_ids.add(s.user_id)

    if user_ids:
        users = session.exec(select(models.User).where(models.User.id.in_(user_ids))).all()
        for u in users:
            names[u.id] = u.full_name or u.email or ""

    for (uid, year), minutes in yearly.items():
        if minutes >= yearly_warn_minutes:
            warnings.append(
                {
                    "code": "yearly_planned_hours_threshold",
                    "user_id": uid,
                    "user_name": names.get(uid, ""),
                    "year": year,
                    "planned_minutes": minutes,
                    "warn_at_minutes": yearly_warn_minutes,
                }
            )

    return {
        "warnings": warnings,
        "params": {
            "max_weekly_minutes": max_weekly_minutes,
            "min_rest_minutes": min_rest_minutes,
            "yearly_warn_minutes": yearly_warn_minutes,
        },
    }


@router.get("/{shift_id}")
def get_shift(
    shift_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_READ))],
    session: Session = Depends(get_session),
) -> dict:
    """Get one shift by id."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    user = session.get(models.User, shift.user_id)
    user_name = (user.full_name or user.email or "") if user else ""
    user_role = user.role.value if user and user.role else ""
    return _shift_to_dict(shift, user_name, user_role)


@router.post("")
def create_shift(
    body: models.ShiftCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create a shift. User must belong to tenant and have role owner, admin, kitchen, bartender, waiter, or receptionist."""
    from datetime import datetime as dt_parse
    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    user = session.exec(
        select(models.User).where(
            models.User.id == body.user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    _require_schedule_shift_access(current_user, body.user_id)
    if user.role not in (models.UserRole.owner, models.UserRole.admin, models.UserRole.kitchen, models.UserRole.bartender, models.UserRole.waiter, models.UserRole.receptionist):
        raise HTTPException(status_code=400, detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist")
    try:
        shift_date = dt_parse.strptime(body.date, "%Y-%m-%d").date()
        start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid date or time format; use YYYY-MM-DD and HH:MM")
    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")
    shift = models.Shift(
        tenant_id=current_user.tenant_id,
        user_id=body.user_id,
        shift_date=shift_date,
        start_time=start_time,
        end_time=end_time,
        label=body.label,
    )
    session.add(shift)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    session.refresh(shift)
    user_name = user.full_name or user.email or ""
    return _shift_to_dict(shift, user_name, user.role.value)


def _date_to_js_weekday(d: date) -> int:
    """Match JavaScript Date.getDay(): Sunday=0 .. Saturday=6."""
    return (d.weekday() + 1) % 7


@router.post("/bulk")
def create_shifts_bulk(
    body: models.ShiftBulkCreate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Create the same shift on selected weekdays for every day in a calendar month.

    When skip_days_with_existing_shift is true, days where the user already has any shift are left unchanged
    so single-day edits and exceptions stay intact.
    """
    from datetime import datetime as dt_parse

    if current_user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Tenant required")
    weekday_set = set(body.weekdays)
    if not weekday_set.issubset(range(7)):
        raise HTTPException(status_code=400, detail="weekdays must be integers 0–6 (Sunday=0 .. Saturday=6)")
    user = session.exec(
        select(models.User).where(
            models.User.id == body.user_id,
            models.User.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    _require_schedule_shift_access(current_user, body.user_id)
    if user.role not in (
        models.UserRole.owner,
        models.UserRole.admin,
        models.UserRole.kitchen,
        models.UserRole.bartender,
        models.UserRole.waiter,
        models.UserRole.receptionist,
    ):
        raise HTTPException(
            status_code=400,
            detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist",
        )
    try:
        start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid start_time or end_time; use HH:MM")
    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")

    first = date(body.year, body.month, 1)
    last_day = monthrange(body.year, body.month)[1]
    created_count = 0
    skipped_existing_count = 0

    for dom in range(1, last_day + 1):
        shift_date = date(body.year, body.month, dom)
        if _date_to_js_weekday(shift_date) not in weekday_set:
            continue
        if body.skip_days_with_existing_shift:
            existing = session.exec(
                select(models.Shift)
                .where(models.Shift.tenant_id == current_user.tenant_id)
                .where(models.Shift.user_id == body.user_id)
                .where(models.Shift.shift_date == shift_date)
                .limit(1)
            ).first()
            if existing is not None:
                skipped_existing_count += 1
                continue
        shift = models.Shift(
            tenant_id=current_user.tenant_id,
            user_id=body.user_id,
            shift_date=shift_date,
            start_time=start_time,
            end_time=end_time,
            label=body.label,
        )
        session.add(shift)
        created_count += 1

    if created_count:
        _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    return {
        "created_count": created_count,
        "skipped_existing_count": skipped_existing_count,
    }


@router.put("/{shift_id}")
def update_shift(
    shift_id: int,
    body: models.ShiftUpdate,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Update a shift."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    _require_schedule_shift_access(current_user, shift.user_id)
    from datetime import datetime as dt_parse
    if body.user_id is not None:
        _require_schedule_shift_access(current_user, body.user_id)
        user = session.exec(
            select(models.User).where(
                models.User.id == body.user_id,
                models.User.tenant_id == current_user.tenant_id,
            )
        ).first()
        if not user:
            raise HTTPException(status_code=400, detail="User not found")
        if user.role not in (models.UserRole.owner, models.UserRole.admin, models.UserRole.kitchen, models.UserRole.bartender, models.UserRole.waiter, models.UserRole.receptionist):
            raise HTTPException(status_code=400, detail="User must have role owner, admin, kitchen, bartender, waiter, or receptionist")
        shift.user_id = body.user_id
    if body.date is not None:
        try:
            shift.shift_date = dt_parse.strptime(body.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format; use YYYY-MM-DD")
    if body.start_time is not None:
        try:
            shift.start_time = dt_parse.strptime(body.start_time[:5], "%H:%M").time()
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid start_time; use HH:MM")
    if body.end_time is not None:
        try:
            shift.end_time = dt_parse.strptime(body.end_time[:5], "%H:%M").time()
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Invalid end_time; use HH:MM")
    if body.label is not None:
        shift.label = body.label
    if shift.start_time >= shift.end_time:
        raise HTTPException(status_code=400, detail="start_time must be before end_time")
    shift.updated_at = datetime.now(timezone.utc)
    session.add(shift)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.commit()
    session.refresh(shift)
    user = session.get(models.User, shift.user_id)
    user_name = (user.full_name or user.email or "") if user else ""
    user_role = user.role.value if user and user.role else ""
    return _shift_to_dict(shift, user_name, user_role)


@router.delete("/{shift_id}")
def delete_shift(
    shift_id: int,
    current_user: Annotated[models.User, Depends(require_permission(Permission.SCHEDULE_WRITE))],
    session: Session = Depends(get_session),
) -> dict:
    """Delete a shift."""
    shift = session.exec(
        select(models.Shift).where(
            models.Shift.id == shift_id,
            models.Shift.tenant_id == current_user.tenant_id,
        )
    ).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    _require_schedule_shift_access(current_user, shift.user_id)
    _mark_working_plan_updated(session, current_user.tenant_id)
    session.delete(shift)
    session.commit()
    return {"deleted": True, "id": shift_id}


