"""Platform owner activation + daily usage notification helpers (#600)."""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlmodel import Session, select

from app import models
from app.owner_signup import platform_operator_notify_email

logger = logging.getLogger(__name__)

DEFAULT_TZ = "Europe/Madrid"
DEFAULT_SEND_TIME = "08:00"
_SEND_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

EVENT_FIRST_MENU_ITEM = "first_menu_item"
EVENT_FIRST_TABLE = "first_table"
EVENT_FIRST_QR_MENU = "first_qr_menu"
EVENT_FIRST_ORDER = "first_order"
EVENT_FIRST_STAFF = "first_staff"
EVENT_THREE_LOGIN_DAYS = "three_login_days"
THREE_LOGIN_DAYS_REQUIRED = 3

ALL_EVENTS = (
    EVENT_FIRST_MENU_ITEM,
    EVENT_FIRST_TABLE,
    EVENT_FIRST_QR_MENU,
    EVENT_FIRST_ORDER,
    EVENT_FIRST_STAFF,
    EVENT_THREE_LOGIN_DAYS,
)

EVENT_LABELS = {
    EVENT_FIRST_MENU_ITEM: "First menu item created",
    EVENT_FIRST_TABLE: "First table created",
    EVENT_FIRST_QR_MENU: "First public menu / QR slug published",
    EVENT_FIRST_ORDER: "First order placed",
    EVENT_FIRST_STAFF: "First staff user invited",
    EVENT_THREE_LOGIN_DAYS: "Staff logged in on 3 different days",
}

_EVENT_SETTING_ATTR = {
    EVENT_FIRST_MENU_ITEM: "event_first_menu_item",
    EVENT_FIRST_TABLE: "event_first_table",
    EVENT_FIRST_QR_MENU: "event_first_qr_menu",
    EVENT_FIRST_ORDER: "event_first_order",
    EVENT_FIRST_STAFF: "event_first_staff",
    EVENT_THREE_LOGIN_DAYS: "event_three_login_days",
}


def normalize_send_time(raw: str | None) -> str:
    if not raw or not isinstance(raw, str):
        return DEFAULT_SEND_TIME
    m = _SEND_TIME_RE.match(raw.strip())
    if not m:
        return DEFAULT_SEND_TIME
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def parse_notify_emails(raw: str | None) -> list[str]:
    if not raw or not isinstance(raw, str):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for part in raw.replace(";", ",").split(","):
        addr = part.strip().lower()
        if not addr or addr in seen:
            continue
        if not _EMAIL_RE.match(addr):
            continue
        if addr.endswith("@example.com"):
            continue
        seen.add(addr)
        out.append(addr)
    return out


def get_or_create_settings(
    session: Session, *, commit: bool = True
) -> models.PlatformActivationSettings:
    row = session.get(models.PlatformActivationSettings, 1)
    if row is not None:
        return row
    row = models.PlatformActivationSettings(id=1)
    session.add(row)
    if commit:
        session.commit()
        session.refresh(row)
    else:
        session.flush()
    return row


def event_toggle_enabled(
    settings: models.PlatformActivationSettings, event_key: str
) -> bool:
    attr = _EVENT_SETTING_ATTR.get(event_key)
    if not attr:
        return False
    return bool(getattr(settings, attr, False))


def recipient_emails(settings: models.PlatformActivationSettings) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    primary = (platform_operator_notify_email() or "").strip().lower()
    if primary and _EMAIL_RE.match(primary) and not primary.endswith("@example.com"):
        seen.add(primary)
        out.append(primary)
    for addr in parse_notify_emails(getattr(settings, "notify_emails", None)):
        if addr not in seen:
            seen.add(addr)
            out.append(addr)
    return out


def distinct_staff_login_days(session: Session, tenant_id: int) -> int:
    """Count distinct Europe/Madrid calendar days with a successful tenant login."""
    stamps = session.exec(
        select(models.LoginEvent.logged_in_at).where(
            models.LoginEvent.tenant_id == tenant_id
        )
    ).all()
    zone = platform_zone()
    days: set[date] = set()
    for ts in stamps:
        if ts is None:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        days.add(ts.astimezone(zone).date())
    return len(days)


def _event_condition_met(session: Session, tenant_id: int, event_key: str) -> bool:
    if event_key == EVENT_THREE_LOGIN_DAYS:
        return distinct_staff_login_days(session, tenant_id) >= THREE_LOGIN_DAYS_REQUIRED
    if event_key == EVENT_FIRST_MENU_ITEM:
        n = session.exec(
            select(func.count())
            .select_from(models.Product)
            .where(models.Product.tenant_id == tenant_id)
        ).one()
        return int(n or 0) == 1
    if event_key == EVENT_FIRST_TABLE:
        n = session.exec(
            select(func.count())
            .select_from(models.Table)
            .where(models.Table.tenant_id == tenant_id)
        ).one()
        return int(n or 0) == 1
    if event_key == EVENT_FIRST_QR_MENU:
        tenant = session.get(models.Tenant, tenant_id)
        return bool(tenant and (getattr(tenant, "public_slug", None) or "").strip())
    if event_key == EVENT_FIRST_ORDER:
        n = session.exec(
            select(func.count())
            .select_from(models.Order)
            .where(models.Order.tenant_id == tenant_id)
        ).one()
        return int(n or 0) == 1
    if event_key == EVENT_FIRST_STAFF:
        n = session.exec(
            select(func.count())
            .select_from(models.User)
            .where(
                models.User.tenant_id == tenant_id,
                models.User.role != models.UserRole.owner,
            )
        ).one()
        return int(n or 0) == 1
    return False


def claim_activation_event(
    session: Session, tenant_id: int, event_key: str, *, commit: bool = True
) -> bool:
    """
    Idempotently claim a pending activation marker when settings allow and the
    milestone condition is met. Returns True when a new pending row was inserted.
    """
    if event_key not in ALL_EVENTS or tenant_id < 1:
        return False
    settings = get_or_create_settings(session, commit=commit)
    if not bool(settings.enabled):
        return False
    if not event_toggle_enabled(settings, event_key):
        return False
    existing = session.exec(
        select(models.PlatformTenantActivationEvent).where(
            models.PlatformTenantActivationEvent.tenant_id == tenant_id,
            models.PlatformTenantActivationEvent.event_key == event_key,
        )
    ).first()
    if existing is not None:
        return False
    if not _event_condition_met(session, tenant_id, event_key):
        return False
    row = models.PlatformTenantActivationEvent(
        tenant_id=tenant_id,
        event_key=event_key,
        notified_at=None,
    )
    session.add(row)
    if commit:
        try:
            session.commit()
        except Exception:
            session.rollback()
            logger.info(
                "Activation event claim race tenant_id=%s event=%s",
                tenant_id,
                event_key,
            )
            return False
    else:
        try:
            session.flush()
        except Exception:
            logger.info(
                "Activation event flush race tenant_id=%s event=%s",
                tenant_id,
                event_key,
            )
            return False
    return True


def claim_activation_event_best_effort(tenant_id: int | None, event_key: str) -> None:
    """Open a short-lived session after the caller's commit (never raises)."""
    if tenant_id is None:
        return
    try:
        from app.db import engine

        with Session(engine) as session:
            claimed = claim_activation_event(session, int(tenant_id), event_key)
            if claimed:
                logger.info(
                    "Activation event claimed tenant_id=%s event=%s",
                    tenant_id,
                    event_key,
                )
    except Exception as e:
        logger.warning(
            "Activation claim failed tenant_id=%s event=%s: %s",
            tenant_id,
            event_key,
            e,
            exc_info=True,
        )


def claim_ready_three_login_day_events(session: Session, *, limit: int = 40) -> int:
    """Claim the 3-login-day milestone for tenants that already qualify."""
    settings = get_or_create_settings(session)
    if not bool(settings.enabled) or not event_toggle_enabled(
        settings, EVENT_THREE_LOGIN_DAYS
    ):
        return 0
    claimed_tids = {
        int(tid)
        for tid in session.exec(
            select(models.PlatformTenantActivationEvent.tenant_id).where(
                models.PlatformTenantActivationEvent.event_key == EVENT_THREE_LOGIN_DAYS
            )
        ).all()
        if tid is not None
    }
    local_day = func.date(func.timezone(DEFAULT_TZ, models.LoginEvent.logged_in_at))
    candidate_q = (
        select(models.LoginEvent.tenant_id)
        .where(models.LoginEvent.tenant_id.is_not(None))  # type: ignore[union-attr]
        .group_by(models.LoginEvent.tenant_id)
        .having(func.count(func.distinct(local_day)) >= THREE_LOGIN_DAYS_REQUIRED)
        .limit(200)
    )
    if claimed_tids:
        candidate_q = candidate_q.where(
            models.LoginEvent.tenant_id.not_in(claimed_tids)  # type: ignore[union-attr]
        )
    candidate_tids = session.exec(candidate_q).all()
    claimed = 0
    for tid in candidate_tids:
        if tid is None or int(tid) in claimed_tids:
            continue
        if claim_activation_event(session, int(tid), EVENT_THREE_LOGIN_DAYS):
            claimed += 1
            if claimed >= limit:
                break
    return claimed


@dataclass
class ActivationTenantDetails:
    """Contact + usage facts for platform activation outreach emails."""

    tenant_id: int
    tenant_name: str
    owner_email: str | None
    owner_name: str | None
    tenant_contact_email: str | None
    phone: str | None
    public_slug: str | None
    registered_at: datetime | None
    menu_item_count: int
    login_count: int
    staff_user_count: int


def load_activation_tenant_details(
    session: Session, tenant: models.Tenant
) -> ActivationTenantDetails:
    tid = int(tenant.id or 0)
    owner = session.exec(
        select(models.User)
        .where(
            models.User.tenant_id == tid,
            models.User.role == models.UserRole.owner,
        )
        .order_by(models.User.id.asc())
        .limit(1)
    ).first()
    menu_item_count = int(
        session.exec(
            select(func.count())
            .select_from(models.Product)
            .where(models.Product.tenant_id == tid)
        ).one()
        or 0
    )
    login_count = int(
        session.exec(
            select(func.count())
            .select_from(models.LoginEvent)
            .where(models.LoginEvent.tenant_id == tid)
        ).one()
        or 0
    )
    staff_user_count = int(
        session.exec(
            select(func.count())
            .select_from(models.User)
            .where(models.User.tenant_id == tid)
        ).one()
        or 0
    )
    owner_email = (owner.email or "").strip() if owner else ""
    owner_name = (owner.full_name or "").strip() if owner else ""
    tenant_contact = (getattr(tenant, "email", None) or "").strip()
    phone = (getattr(tenant, "phone", None) or "").strip()
    slug = (getattr(tenant, "public_slug", None) or "").strip()
    return ActivationTenantDetails(
        tenant_id=tid,
        tenant_name=(tenant.name or "").strip() or f"Tenant #{tid}",
        owner_email=owner_email or None,
        owner_name=owner_name or None,
        tenant_contact_email=tenant_contact or None,
        phone=phone or None,
        public_slug=slug or None,
        registered_at=getattr(tenant, "created_at", None),
        menu_item_count=menu_item_count,
        login_count=login_count,
        staff_user_count=staff_user_count,
    )


def _format_registered_at(value: datetime | None) -> str:
    if value is None:
        return "unknown"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    local = value.astimezone(platform_zone())
    return local.strftime("%Y-%m-%d %H:%M %Z")


def render_activation_email(
    *,
    tenant: models.Tenant,
    event_key: str,
    details: ActivationTenantDetails | None = None,
    session: Session | None = None,
) -> tuple[str, str, str]:
    """
    Build the activation milestone email.

    Prefer passing ``details`` (or ``session`` so details can be loaded). Without
    either, only the basic tenant name/id line is included.
    """
    label = EVENT_LABELS.get(event_key, event_key)
    tid = tenant.id if tenant.id is not None else "-"
    name = (tenant.name or "").strip() or f"Tenant #{tid}"
    if details is None and session is not None:
        details = load_activation_tenant_details(session, tenant)
    if details is not None:
        name = details.tenant_name
        tid = details.tenant_id

    subject = f"Activation: {label} - {name}"
    heading = "Restaurant activation milestone"
    intro = (
        f"Tenant #{tid} ({name}) reached: {label}. "
        "Use the contact details below to congratulate or offer help."
    )

    detail_lines: list[str] = []
    if details is not None:
        contact_email = details.owner_email or details.tenant_contact_email
        if details.owner_email:
            owner_bit = details.owner_email
            if details.owner_name:
                owner_bit = f"{details.owner_name} <{details.owner_email}>"
            detail_lines.append(f"Owner email: {owner_bit}")
        if (
            details.tenant_contact_email
            and details.tenant_contact_email.lower()
            != (details.owner_email or "").lower()
        ):
            detail_lines.append(f"Restaurant contact email: {details.tenant_contact_email}")
        if not contact_email:
            detail_lines.append("Owner email: (not found)")
        if details.phone:
            detail_lines.append(f"Phone: {details.phone}")
        detail_lines.append(f"Registered: {_format_registered_at(details.registered_at)}")
        detail_lines.append(f"Menu items: {details.menu_item_count}")
        detail_lines.append(f"Staff logins (total): {details.login_count}")
        detail_lines.append(f"Staff users: {details.staff_user_count}")
        if details.public_slug:
            detail_lines.append(f"Public menu slug: {details.public_slug}")
    else:
        detail_lines.append("(Tenant details unavailable in this send path.)")

    footer = "Automated Satisfecho platform notice. Configure under /platform/settings."
    details_html = "".join(f"<li>{html.escape(line)}</li>" for line in detail_lines)
    html_body = f"""
    <div style="max-width:600px;margin:0 auto;padding:20px;font-family:Arial,sans-serif;color:#333;">
      <h1>{html.escape(heading)}</h1>
      <p>{html.escape(intro)}</p>
      <h2>Tenant details</h2>
      <ul>{details_html}</ul>
      <p>Reply or write to the owner email above to contact them directly.</p>
      <hr>
      <p style="color:#666;font-size:12px;">{html.escape(footer)}</p>
    </div>
    """
    text_body = "\n".join(
        [
            heading,
            "",
            intro,
            "",
            "Tenant details:",
            *[f"- {line}" for line in detail_lines],
            "",
            "Reply or write to the owner email above to contact them directly.",
            "",
            footer,
        ]
    )
    return subject, html_body, text_body


@dataclass
class DailyUsagePayload:
    report_day: date
    new_signups: list[tuple[int, str]]
    active_login_tenants: list[tuple[int, str, int]]
    engaged_tenants: list[tuple[int, str, int]]
    dormant_tenants: list[tuple[int, str]]


def platform_zone() -> ZoneInfo:
    try:
        return ZoneInfo(DEFAULT_TZ)
    except Exception:
        return ZoneInfo("UTC")


def platform_local_now(now_utc: datetime | None = None) -> datetime:
    utc = now_utc or datetime.now(timezone.utc)
    if utc.tzinfo is None:
        utc = utc.replace(tzinfo=timezone.utc)
    return utc.astimezone(platform_zone())


def should_send_daily_summary(
    settings: models.PlatformActivationSettings,
    now_utc: datetime | None = None,
) -> bool:
    if not bool(settings.enabled) or not bool(settings.daily_summary_enabled):
        return False
    local = platform_local_now(now_utc)
    hhmm = normalize_send_time(getattr(settings, "daily_summary_send_time", None))
    hour, minute = map(int, hhmm.split(":"))
    if (local.hour, local.minute) < (hour, minute):
        return False
    last = getattr(settings, "daily_summary_last_sent_on", None)
    if last is not None and last >= local.date():
        return False
    return True


def build_daily_usage_payload(
    session: Session,
    *,
    report_day: date | None = None,
) -> DailyUsagePayload:
    local_today = platform_local_now().date()
    day = report_day or (local_today - timedelta(days=1))
    start_local = datetime.combine(day, time.min, tzinfo=platform_zone())
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.astimezone(timezone.utc)
    end_utc = end_local.astimezone(timezone.utc)

    new_rows = session.exec(
        select(models.Tenant)
        .where(
            models.Tenant.created_at >= start_utc,
            models.Tenant.created_at < end_utc,
            models.Tenant.soft_deleted_at.is_(None),  # type: ignore[union-attr]
        )
        .order_by(models.Tenant.id)
        .limit(50)
    ).all()
    new_signups = [(int(t.id or 0), (t.name or "").strip() or f"#{t.id}") for t in new_rows]

    login_counts = session.exec(
        select(
            models.LoginEvent.tenant_id,
            func.count(models.LoginEvent.id),
        )
        .where(
            models.LoginEvent.tenant_id.is_not(None),  # type: ignore[union-attr]
            models.LoginEvent.logged_in_at >= start_utc,
            models.LoginEvent.logged_in_at < end_utc,
        )
        .group_by(models.LoginEvent.tenant_id)
        .order_by(func.count(models.LoginEvent.id).desc())
        .limit(40)
    ).all()
    active_login_tenants: list[tuple[int, str, int]] = []
    for tid, cnt in login_counts:
        if tid is None:
            continue
        t = session.get(models.Tenant, int(tid))
        if t is None or getattr(t, "soft_deleted_at", None):
            continue
        active_login_tenants.append(
            (int(tid), (t.name or "").strip() or f"#{tid}", int(cnt or 0))
        )

    week_start = end_utc - timedelta(days=7)
    day_buckets = session.exec(
        select(
            models.LoginEvent.tenant_id,
            func.count(func.distinct(func.date_trunc("day", models.LoginEvent.logged_in_at))),
        )
        .where(
            models.LoginEvent.tenant_id.is_not(None),  # type: ignore[union-attr]
            models.LoginEvent.logged_in_at >= week_start,
            models.LoginEvent.logged_in_at < end_utc,
        )
        .group_by(models.LoginEvent.tenant_id)
        .having(
            func.count(func.distinct(func.date_trunc("day", models.LoginEvent.logged_in_at)))
            >= 2
        )
        .order_by(
            func.count(func.distinct(func.date_trunc("day", models.LoginEvent.logged_in_at))).desc()
        )
        .limit(40)
    ).all()
    engaged_tenants: list[tuple[int, str, int]] = []
    for tid, days_n in day_buckets:
        if tid is None:
            continue
        t = session.get(models.Tenant, int(tid))
        if t is None or getattr(t, "soft_deleted_at", None):
            continue
        engaged_tenants.append(
            (int(tid), (t.name or "").strip() or f"#{tid}", int(days_n or 0))
        )

    dormant_cutoff = end_utc - timedelta(days=14)
    dormant_tenants: list[tuple[int, str]] = []
    recent_tenants = session.exec(
        select(models.Tenant)
        .where(
            models.Tenant.soft_deleted_at.is_(None),  # type: ignore[union-attr]
            models.Tenant.created_at < dormant_cutoff,
        )
        .order_by(models.Tenant.id.desc())
        .limit(200)
    ).all()
    for t in recent_tenants:
        if t.id is None:
            continue
        last_login = session.exec(
            select(func.max(models.LoginEvent.logged_in_at)).where(
                models.LoginEvent.tenant_id == t.id
            )
        ).one()
        if last_login is None or last_login < dormant_cutoff:
            dormant_tenants.append((int(t.id), (t.name or "").strip() or f"#{t.id}"))
        if len(dormant_tenants) >= 25:
            break

    return DailyUsagePayload(
        report_day=day,
        new_signups=new_signups,
        active_login_tenants=active_login_tenants,
        engaged_tenants=engaged_tenants,
        dormant_tenants=dormant_tenants,
    )


def render_daily_usage_email(payload: DailyUsagePayload) -> tuple[str, str, str]:
    day_s = payload.report_day.isoformat()
    subject = f"Platform daily usage - {day_s}"
    heading = f"Platform usage summary for {day_s}"

    def _list_block(title: str, rows: list[str]) -> str:
        if not rows:
            return f"<h2>{html.escape(title)}</h2><p>None</p>"
        items = "".join(f"<li>{html.escape(r)}</li>" for r in rows)
        return f"<h2>{html.escape(title)}</h2><ul>{items}</ul>"

    signup_lines = [f"#{tid} {name}" for tid, name in payload.new_signups]
    active_lines = [
        f"#{tid} {name} ({cnt} logins)" for tid, name, cnt in payload.active_login_tenants
    ]
    engaged_lines = [
        f"#{tid} {name} ({days} active days / 7d)"
        for tid, name, days in payload.engaged_tenants
    ]
    dormant_lines = [f"#{tid} {name}" for tid, name in payload.dormant_tenants]

    html_body = f"""
    <div style="max-width:640px;margin:0 auto;padding:20px;font-family:Arial,sans-serif;color:#333;">
      <h1>{html.escape(heading)}</h1>
      <p>Tenant-level signals only (no people tracking). Use this to spot who needs help vs who is succeeding.</p>
      {_list_block(f"New signups ({len(signup_lines)})", signup_lines)}
      {_list_block(f"Logins that day ({len(active_lines)})", active_lines)}
      {_list_block(f"Engaged (2+ login days in last 7) ({len(engaged_lines)})", engaged_lines)}
      {_list_block(f"Quiet 14+ days sample ({len(dormant_lines)})", dormant_lines)}
      <hr>
      <p style="color:#666;font-size:12px;">Automated Satisfecho platform notice. Configure under /platform/settings.</p>
    </div>
    """
    text_body = "\n".join(
        [
            heading,
            "",
            f"New signups ({len(signup_lines)}):",
            *(signup_lines or ["None"]),
            "",
            f"Logins that day ({len(active_lines)}):",
            *(active_lines or ["None"]),
            "",
            f"Engaged 7d ({len(engaged_lines)}):",
            *(engaged_lines or ["None"]),
            "",
            f"Quiet 14+ days sample ({len(dormant_lines)}):",
            *(dormant_lines or ["None"]),
        ]
    )
    return subject, html_body, text_body


def settings_public(row: models.PlatformActivationSettings) -> dict[str, Any]:
    return {
        "enabled": bool(row.enabled),
        "notify_emails": row.notify_emails,
        "event_first_menu_item": bool(row.event_first_menu_item),
        "event_first_table": bool(row.event_first_table),
        "event_first_qr_menu": bool(row.event_first_qr_menu),
        "event_first_order": bool(row.event_first_order),
        "event_first_staff": bool(row.event_first_staff),
        "event_three_login_days": bool(getattr(row, "event_three_login_days", True)),
        "daily_summary_enabled": bool(row.daily_summary_enabled),
        "daily_summary_send_time": normalize_send_time(row.daily_summary_send_time),
        "daily_summary_last_sent_on": (
            row.daily_summary_last_sent_on.isoformat()
            if row.daily_summary_last_sent_on
            else None
        ),
        "primary_recipient": (platform_operator_notify_email() or "").strip() or None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }
