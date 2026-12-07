"""Staff + settings API for waiter service-run checklist (#555)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from . import models
from . import service_run as svc
from .db import get_session
from .permissions import Permission, require_permission

router = APIRouter(tags=["Service run"])


def _require_tenant(user: models.User) -> int:
    if not user.tenant_id:
        raise HTTPException(status_code=400, detail="Tenant required")
    return int(user.tenant_id)


def _get_tenant(session: Session, tenant_id: int) -> models.Tenant:
    tenant = session.get(models.Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


def _get_table(session: Session, tenant_id: int, table_id: int) -> models.Table:
    table = session.get(models.Table, table_id)
    if not table or table.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Table not found")
    return table


def _get_flow(session: Session, tenant_id: int, flow_id: int) -> models.ServiceRunFlow:
    flow = session.get(models.ServiceRunFlow, flow_id)
    if not flow or flow.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Flow not found")
    return flow


def _settings_payload(session: Session, tenant: models.Tenant) -> dict[str, Any]:
    return {
        "service_run_enabled": bool(getattr(tenant, "service_run_enabled", False)),
        "service_run_default_flow_id": getattr(tenant, "service_run_default_flow_id", None),
        "flows": svc.list_flows_with_steps(session, tenant.id or 0),
    }


@router.get("/tenant/service-run")
def get_service_run_settings(
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_READ)),
):
    tenant_id = _require_tenant(current_user)
    tenant = _get_tenant(session, tenant_id)
    return _settings_payload(session, tenant)


@router.put("/tenant/service-run")
def update_service_run_settings(
    body: models.ServiceRunSettingsUpdate,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    tenant = _get_tenant(session, tenant_id)
    data = body.model_dump(exclude_unset=True)

    if "service_run_default_flow_id" in data:
        fid = data["service_run_default_flow_id"]
        if fid is not None:
            _get_flow(session, tenant_id, int(fid))
        tenant.service_run_default_flow_id = fid

    enabling = False
    if "service_run_enabled" in data:
        enabling = bool(data["service_run_enabled"]) and not bool(tenant.service_run_enabled)
        tenant.service_run_enabled = bool(data["service_run_enabled"])

    seed = bool(data.get("seed_default_dinner")) or enabling
    if seed or (tenant.service_run_enabled and tenant.service_run_default_flow_id is None):
        svc.ensure_default_flow_if_needed(session, tenant)

    session.add(tenant)
    session.commit()
    session.refresh(tenant)
    return _settings_payload(session, tenant)


@router.post("/tenant/service-run/flows")
def create_service_run_flow(
    body: models.ServiceRunFlowCreate,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    now = datetime.now(timezone.utc)
    name = (body.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")
    flow = models.ServiceRunFlow(
        tenant_id=tenant_id,
        name=name[:128],
        enabled=bool(body.enabled),
        sort_order=int(body.sort_order or 0),
        created_at=now,
        updated_at=now,
    )
    session.add(flow)
    session.commit()
    session.refresh(flow)
    return svc.flow_to_dict(flow, [])


@router.put("/tenant/service-run/flows/{flow_id}")
def update_service_run_flow(
    flow_id: int,
    body: models.ServiceRunFlowUpdate,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    flow = _get_flow(session, tenant_id, flow_id)
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise HTTPException(status_code=400, detail="name is required")
        flow.name = name[:128]
    if "enabled" in data and data["enabled"] is not None:
        flow.enabled = bool(data["enabled"])
    if "sort_order" in data and data["sort_order"] is not None:
        flow.sort_order = int(data["sort_order"])
    flow.updated_at = datetime.now(timezone.utc)
    session.add(flow)
    session.commit()
    session.refresh(flow)
    steps = svc.load_enabled_steps(session, tenant_id, flow_id)
    # include disabled too for editor
    all_steps = session.exec(
        select(models.ServiceRunStep)
        .where(
            models.ServiceRunStep.tenant_id == tenant_id,
            models.ServiceRunStep.flow_id == flow_id,
        )
        .order_by(models.ServiceRunStep.sort_order, models.ServiceRunStep.id)
    ).all()
    return svc.flow_to_dict(flow, list(all_steps) if all_steps else steps)


@router.put("/tenant/service-run/flows/{flow_id}/steps")
def replace_service_run_steps(
    flow_id: int,
    body: models.ServiceRunStepsReplace,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    flow = _get_flow(session, tenant_id, flow_id)
    now = datetime.now(timezone.utc)
    existing = session.exec(
        select(models.ServiceRunStep).where(
            models.ServiceRunStep.tenant_id == tenant_id,
            models.ServiceRunStep.flow_id == flow_id,
        )
    ).all()
    for step in existing:
        session.delete(step)
    session.flush()

    seen: set[str] = set()
    created: list[models.ServiceRunStep] = []
    for idx, raw in enumerate(body.steps or []):
        key = (raw.step_key or "").strip().lower().replace(" ", "_")
        if not key:
            raise HTTPException(status_code=400, detail="step_key is required")
        if key in seen:
            raise HTTPException(status_code=400, detail=f"Duplicate step_key: {key}")
        seen.add(key)
        title = (raw.title or "").strip() or key
        step = models.ServiceRunStep(
            tenant_id=tenant_id,
            flow_id=flow_id,
            step_key=key[:64],
            title=title[:128],
            instruction=(raw.instruction or "")[:500],
            reminders=svc._normalize_reminders(raw.reminders),
            optional=bool(raw.optional),
            enabled=bool(raw.enabled),
            sort_order=int(raw.sort_order if raw.sort_order is not None else (idx + 1) * 10),
            trigger_hint=(raw.trigger_hint or None),
            created_at=now,
            updated_at=now,
        )
        session.add(step)
        created.append(step)

    flow.updated_at = now
    session.add(flow)
    session.commit()
    for step in created:
        session.refresh(step)
    session.refresh(flow)
    return svc.flow_to_dict(flow, created)


@router.delete("/tenant/service-run/flows/{flow_id}")
def delete_service_run_flow(
    flow_id: int,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    tenant = _get_tenant(session, tenant_id)
    flow = _get_flow(session, tenant_id, flow_id)

    # Clear overrides pointing at this flow
    tables = session.exec(
        select(models.Table).where(
            models.Table.tenant_id == tenant_id,
            models.Table.service_run_flow_id == flow_id,
        )
    ).all()
    for t in tables:
        t.service_run_flow_id = None
        session.add(t)
    floors = session.exec(
        select(models.Floor).where(
            models.Floor.tenant_id == tenant_id,
            models.Floor.service_run_flow_id == flow_id,
        )
    ).all()
    for f in floors:
        f.service_run_flow_id = None
        session.add(f)
    if tenant.service_run_default_flow_id == flow_id:
        tenant.service_run_default_flow_id = None
        session.add(tenant)

    steps = session.exec(
        select(models.ServiceRunStep).where(
            models.ServiceRunStep.tenant_id == tenant_id,
            models.ServiceRunStep.flow_id == flow_id,
        )
    ).all()
    for step in steps:
        session.delete(step)
    session.delete(flow)
    session.commit()
    return {"status": "ok", "id": flow_id}


@router.get("/tables/{table_id}/service-run")
def get_table_service_run(
    table_id: int,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.TABLE_READ)),
):
    tenant_id = _require_tenant(current_user)
    tenant = _get_tenant(session, tenant_id)
    table = _get_table(session, tenant_id, table_id)
    return svc.build_table_service_run_state(
        session, tenant=tenant, table=table, current_user=current_user
    )


@router.post("/tables/{table_id}/service-run/steps/{step_key}")
def fulfill_table_service_run_step(
    table_id: int,
    step_key: str,
    body: models.ServiceRunStepFulfill,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.TABLE_READ)),
):
    tenant_id = _require_tenant(current_user)
    tenant = _get_tenant(session, tenant_id)
    if not svc.tenant_service_run_enabled(tenant):
        raise HTTPException(status_code=400, detail="Service run is disabled")
    table = _get_table(session, tenant_id, table_id)
    flow = svc.resolve_flow_for_table(session, tenant, table)
    if not flow or flow.id is None:
        raise HTTPException(status_code=400, detail="No service run flow configured")

    key = (step_key or "").strip().lower()
    step = session.exec(
        select(models.ServiceRunStep).where(
            models.ServiceRunStep.tenant_id == tenant_id,
            models.ServiceRunStep.flow_id == flow.id,
            models.ServiceRunStep.step_key == key,
            models.ServiceRunStep.enabled == True,  # noqa: E712
        )
    ).first()
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")

    status = (body.status or "").strip().lower()
    if status not in ("done", "skipped"):
        raise HTTPException(status_code=400, detail="status must be done or skipped")
    if status == "skipped" and not step.optional:
        raise HTTPException(status_code=400, detail="Only optional steps can be skipped")

    order_id = table.active_order_id
    if order_id:
        order = session.get(models.Order, order_id)
        if not order or order.tenant_id != tenant_id:
            order_id = None

    note = (body.note or "").strip() or None
    if note:
        note = note[:280]

    event = models.TableServiceStepEvent(
        tenant_id=tenant_id,
        table_id=table_id,
        order_id=order_id,
        flow_id=flow.id,
        step_key=key,
        status=status,
        fulfilled_at=datetime.now(timezone.utc),
        fulfilled_by_user_id=current_user.id,
        note=note,
    )
    session.add(event)
    session.commit()
    session.refresh(event)
    state = svc.build_table_service_run_state(
        session, tenant=tenant, table=table, current_user=current_user
    )
    state["last_event"] = svc.event_to_dict(event)
    return state


@router.put("/tables/{table_id}/service-run-override")
def update_table_service_run_override(
    table_id: int,
    body: models.ServiceRunTableOverrideUpdate,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    table = _get_table(session, tenant_id, table_id)
    fid = body.service_run_flow_id
    if fid is not None:
        _get_flow(session, tenant_id, int(fid))
    table.service_run_flow_id = fid
    session.add(table)
    session.commit()
    session.refresh(table)
    return {
        "table_id": table.id,
        "service_run_flow_id": table.service_run_flow_id,
    }


@router.put("/floors/{floor_id}/service-run-override")
def update_floor_service_run_override(
    floor_id: int,
    body: models.ServiceRunTableOverrideUpdate,
    session: Session = Depends(get_session),
    current_user: models.User = Depends(require_permission(Permission.SETTINGS_UPDATE)),
):
    tenant_id = _require_tenant(current_user)
    floor = session.get(models.Floor, floor_id)
    if not floor or floor.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Floor not found")
    fid = body.service_run_flow_id
    if fid is not None:
        _get_flow(session, tenant_id, int(fid))
    floor.service_run_flow_id = fid
    session.add(floor)
    session.commit()
    session.refresh(floor)
    return {
        "floor_id": floor.id,
        "service_run_flow_id": floor.service_run_flow_id,
    }
