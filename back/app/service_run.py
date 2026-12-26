"""Waiter service-run checklist helpers (#555)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session, col, select

from . import models
from .loyalty_service import vip_tier_for_lifetime
from .table_helpers import get_tenant_floor

DEFAULT_DINNER_FLOW_NAME = "Dinner"

# Seeded when feature is enabled and no flows exist (docs/0119).
DEFAULT_DINNER_STEPS: list[dict[str, Any]] = [
    {
        "step_key": "welcome",
        "title": "Welcome",
        "instruction": "Welcome the guests. Bring cards. Offer the special of the day. Ask for a first drink.",
        "reminders": ["Menus clean", "Greet by name if known"],
        "optional": False,
        "trigger_hint": "on_seat",
        "sort_order": 10,
    },
    {
        "step_key": "settle",
        "title": "Settle",
        "instruction": "Ask about allergies if not on file. Offer water / bread / snack if the house uses them.",
        "reminders": ["Write allergies on the check"],
        "optional": False,
        "trigger_hint": "after_minutes",
        "sort_order": 20,
    },
    {
        "step_key": "take_order",
        "title": "Take order",
        "instruction": "Take the order. Repeat it back. Send / fire courses when the table is ready.",
        "reminders": ["Allergen and spice call-outs"],
        "optional": False,
        "trigger_hint": "after_minutes",
        "sort_order": 30,
    },
    {
        "step_key": "check_back",
        "title": "Check-back",
        "instruction": "Ask if everything is good. Fix anything missing.",
        "reminders": ["Clear empty starter plates when natural"],
        "optional": False,
        "trigger_hint": "after_items_delivered",
        "sort_order": 40,
    },
    {
        "step_key": "beverage_round",
        "title": "Beverage round",
        "instruction": "Offer more wine, beer, or water. Check the table is comfortable.",
        "reminders": ["Bottle label faces the guest", "Clean / full glasses"],
        "optional": False,
        "trigger_hint": "after_minutes",
        "sort_order": 50,
    },
    {
        "step_key": "dessert",
        "title": "Dessert",
        "instruction": "Offer postre, dessert specials, coffee, digestif, or cocktail.",
        "reminders": ["Clear mains before dessert menus"],
        "optional": False,
        "trigger_hint": "after_items_delivered",
        "sort_order": 60,
    },
    {
        "step_key": "close",
        "title": "Close",
        "instruction": "When they ask, present the bill path. Thank them.",
        "reminders": ["Final crumb and glass pass"],
        "optional": True,
        "trigger_hint": "after_minutes",
        "sort_order": 70,
    },
]


def tenant_service_run_enabled(tenant: models.Tenant | None) -> bool:
    return bool(tenant and getattr(tenant, "service_run_enabled", False))


def _normalize_reminders(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        out: list[str] = []
        for item in raw:
            text = str(item or "").strip()
            if text:
                out.append(text[:120])
        return out[:8]
    return []


def step_to_dict(step: models.ServiceRunStep) -> dict[str, Any]:
    return {
        "id": step.id,
        "tenant_id": step.tenant_id,
        "flow_id": step.flow_id,
        "step_key": step.step_key,
        "title": step.title,
        "instruction": step.instruction or "",
        "reminders": _normalize_reminders(step.reminders),
        "optional": bool(step.optional),
        "enabled": bool(step.enabled),
        "sort_order": int(step.sort_order or 0),
        "trigger_hint": step.trigger_hint,
    }


def flow_to_dict(
    flow: models.ServiceRunFlow,
    steps: list[models.ServiceRunStep] | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": flow.id,
        "tenant_id": flow.tenant_id,
        "name": flow.name,
        "enabled": bool(flow.enabled),
        "sort_order": int(flow.sort_order or 0),
        "created_at": flow.created_at.isoformat() if flow.created_at else None,
        "updated_at": flow.updated_at.isoformat() if flow.updated_at else None,
    }
    if steps is not None:
        ordered = sorted(steps, key=lambda s: (s.sort_order or 0, s.id or 0))
        data["steps"] = [step_to_dict(s) for s in ordered]
    return data


def list_flows_with_steps(session: Session, tenant_id: int) -> list[dict[str, Any]]:
    flows = session.exec(
        select(models.ServiceRunFlow)
        .where(models.ServiceRunFlow.tenant_id == tenant_id)
        .order_by(col(models.ServiceRunFlow.sort_order), col(models.ServiceRunFlow.id))
    ).all()
    if not flows:
        return []
    flow_ids = [f.id for f in flows if f.id is not None]
    steps = session.exec(
        select(models.ServiceRunStep).where(
            models.ServiceRunStep.tenant_id == tenant_id,
            col(models.ServiceRunStep.flow_id).in_(flow_ids),
        )
    ).all()
    by_flow: dict[int, list[models.ServiceRunStep]] = {fid: [] for fid in flow_ids}
    for step in steps:
        by_flow.setdefault(step.flow_id, []).append(step)
    return [flow_to_dict(f, by_flow.get(f.id or 0, [])) for f in flows]


def seed_default_dinner_flow(session: Session, tenant_id: int) -> models.ServiceRunFlow:
    """Create Dinner flow + default steps. Caller commits."""
    now = datetime.now(timezone.utc)
    flow = models.ServiceRunFlow(
        tenant_id=tenant_id,
        name=DEFAULT_DINNER_FLOW_NAME,
        enabled=True,
        sort_order=0,
        created_at=now,
        updated_at=now,
    )
    session.add(flow)
    session.flush()
    for raw in DEFAULT_DINNER_STEPS:
        session.add(
            models.ServiceRunStep(
                tenant_id=tenant_id,
                flow_id=flow.id,
                step_key=raw["step_key"],
                title=raw["title"],
                instruction=raw["instruction"],
                reminders=list(raw.get("reminders") or []),
                optional=bool(raw.get("optional")),
                enabled=True,
                sort_order=int(raw.get("sort_order") or 0),
                trigger_hint=raw.get("trigger_hint"),
                created_at=now,
                updated_at=now,
            )
        )
    session.flush()
    return flow


def ensure_default_flow_if_needed(
    session: Session, tenant: models.Tenant
) -> models.ServiceRunFlow | None:
    """When enabling with no flows, seed Dinner and set as default."""
    if tenant.id is None:
        return None
    existing = session.exec(
        select(models.ServiceRunFlow).where(models.ServiceRunFlow.tenant_id == tenant.id)
    ).first()
    if existing:
        if tenant.service_run_default_flow_id is None and existing.id is not None:
            tenant.service_run_default_flow_id = existing.id
            session.add(tenant)
        return existing
    flow = seed_default_dinner_flow(session, tenant.id)
    tenant.service_run_default_flow_id = flow.id
    session.add(tenant)
    return flow


def resolve_flow_for_table(
    session: Session,
    tenant: models.Tenant,
    table: models.Table,
) -> models.ServiceRunFlow | None:
    """Table override → floor override → tenant default."""
    tid = tenant.id
    if tid is None:
        return None

    def _load(flow_id: int | None) -> models.ServiceRunFlow | None:
        if not flow_id:
            return None
        flow = session.get(models.ServiceRunFlow, flow_id)
        if not flow or flow.tenant_id != tid or not flow.enabled:
            return None
        return flow

    flow = _load(getattr(table, "service_run_flow_id", None))
    if flow:
        return flow

    if table.floor_id:
        floor = get_tenant_floor(session, table.floor_id, tid)
        if floor:
            flow = _load(getattr(floor, "service_run_flow_id", None))
            if flow:
                return flow

    return _load(getattr(tenant, "service_run_default_flow_id", None))


def visit_anchor_at(
    table: models.Table,
    order: models.Order | None,
) -> datetime | None:
    """Start of the open visit used to filter step events."""
    candidates: list[datetime] = []
    if table.activated_at:
        candidates.append(table.activated_at)
    if order and order.created_at:
        candidates.append(order.created_at)
    if not candidates:
        return None
    return min(candidates)


def load_enabled_steps(
    session: Session, tenant_id: int, flow_id: int
) -> list[models.ServiceRunStep]:
    steps = session.exec(
        select(models.ServiceRunStep)
        .where(
            models.ServiceRunStep.tenant_id == tenant_id,
            models.ServiceRunStep.flow_id == flow_id,
            models.ServiceRunStep.enabled == True,  # noqa: E712
        )
        .order_by(col(models.ServiceRunStep.sort_order), col(models.ServiceRunStep.id))
    ).all()
    return list(steps)


def latest_events_for_visit(
    session: Session,
    *,
    tenant_id: int,
    table_id: int,
    since: datetime | None,
) -> dict[str, models.TableServiceStepEvent]:
    stmt = select(models.TableServiceStepEvent).where(
        models.TableServiceStepEvent.tenant_id == tenant_id,
        models.TableServiceStepEvent.table_id == table_id,
    )
    if since is not None:
        stmt = stmt.where(models.TableServiceStepEvent.fulfilled_at >= since)
    stmt = stmt.order_by(
        col(models.TableServiceStepEvent.fulfilled_at).desc(),
        col(models.TableServiceStepEvent.id).desc(),
    )
    events = session.exec(stmt).all()
    latest: dict[str, models.TableServiceStepEvent] = {}
    for ev in events:
        if ev.step_key not in latest:
            latest[ev.step_key] = ev
    return latest


def event_to_dict(ev: models.TableServiceStepEvent) -> dict[str, Any]:
    return {
        "id": ev.id,
        "table_id": ev.table_id,
        "order_id": ev.order_id,
        "flow_id": ev.flow_id,
        "step_key": ev.step_key,
        "status": ev.status,
        "fulfilled_at": ev.fulfilled_at.isoformat() if ev.fulfilled_at else None,
        "fulfilled_by_user_id": ev.fulfilled_by_user_id,
        "note": ev.note,
    }


def guest_strip_for_table(
    session: Session,
    *,
    tenant_id: int,
    table: models.Table,
    order: models.Order | None,
) -> dict[str, Any]:
    """Reservation / order guest name, allergies, optional VIP tier."""
    guest: dict[str, Any] = {
        "customer_name": None,
        "allergies_has": False,
        "allergies_detail": None,
        "vip_tier": None,
        "reservation_id": None,
        "loyalty_membership_id": None,
        "source": None,
    }

    seated = session.exec(
        select(models.Reservation)
        .where(
            models.Reservation.tenant_id == tenant_id,
            models.Reservation.table_id == table.id,
            models.Reservation.status == "seated",
        )
        .order_by(col(models.Reservation.seated_at).desc())
    ).first()
    if seated:
        guest["reservation_id"] = seated.id
        guest["customer_name"] = (seated.customer_name or "").strip() or None
        guest["allergies_has"] = bool(getattr(seated, "allergies_has", False))
        guest["allergies_detail"] = getattr(seated, "allergies_detail", None)
        guest["source"] = "reservation"

    if order:
        if not guest["customer_name"]:
            name = (getattr(order, "customer_name", None) or "").strip()
            if name:
                guest["customer_name"] = name
                guest["source"] = guest["source"] or "order"
        mid = getattr(order, "loyalty_membership_id", None)
        if mid:
            guest["loyalty_membership_id"] = mid
            membership = session.get(models.LoyaltyMembership, mid)
            program = session.exec(
                select(models.LoyaltyProgram).where(
                    models.LoyaltyProgram.tenant_id == tenant_id
                )
            ).first()
            if membership and membership.tenant_id == tenant_id:
                if not guest["customer_name"]:
                    mname = (getattr(membership, "display_name", None) or "").strip()
                    if not mname:
                        mname = (getattr(membership, "email", None) or "").strip()
                    if mname:
                        guest["customer_name"] = mname
                        guest["source"] = guest["source"] or "loyalty"
                lifetime = int(getattr(membership, "lifetime_earn_units", 0) or 0)
                guest["vip_tier"] = vip_tier_for_lifetime(program, lifetime)

    return guest


def build_table_service_run_state(
    session: Session,
    *,
    tenant: models.Tenant,
    table: models.Table,
    current_user: models.User,
) -> dict[str, Any]:
    """Staff GET payload for /tables/{id}/service-run."""
    enabled = tenant_service_run_enabled(tenant)
    order: models.Order | None = None
    if table.active_order_id:
        order = session.get(models.Order, table.active_order_id)
        if order and order.tenant_id != tenant.id:
            order = None

    guest = guest_strip_for_table(
        session, tenant_id=tenant.id or 0, table=table, order=order
    )

    base: dict[str, Any] = {
        "enabled": enabled,
        "table_id": table.id,
        "order_id": order.id if order else None,
        "visit_active": bool(table.is_active or order),
        "flow": None,
        "steps": [],
        "current_step_key": None,
        "guest": guest,
        "override_flow_id": getattr(table, "service_run_flow_id", None),
    }
    if not enabled or tenant.id is None or table.id is None:
        return base

    flow = resolve_flow_for_table(session, tenant, table)
    if not flow or flow.id is None:
        return base

    steps = load_enabled_steps(session, tenant.id, flow.id)
    since = visit_anchor_at(table, order)
    latest = latest_events_for_visit(
        session, tenant_id=tenant.id, table_id=table.id, since=since
    )

    step_rows: list[dict[str, Any]] = []
    current_key: str | None = None
    for step in steps:
        ev = latest.get(step.step_key)
        status = ev.status if ev else None
        row = step_to_dict(step)
        row["fulfillment"] = event_to_dict(ev) if ev else None
        row["completed"] = status in ("done", "skipped")
        step_rows.append(row)
        if current_key is None and not row["completed"]:
            current_key = step.step_key

    base["flow"] = flow_to_dict(flow)
    base["steps"] = step_rows
    base["current_step_key"] = current_key
    base["fulfilled_by_hint_user_id"] = current_user.id
    return base
